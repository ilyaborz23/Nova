import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo
from utils.app_config import AppConfig

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
CALENDAR_URL = "https://www.googleapis.com/calendar/v3"

# As little as possible: the owner's email (to show which account is connected), busy/free times
# (never the titles of the owner's own events) and creating / deleting the events Nova books.
SCOPES = " ".join([
    "openid",
    "email",
    "https://www.googleapis.com/auth/calendar.events.freebusy",  # a non-sensitive scope for Google's review
    "https://www.googleapis.com/auth/calendar.events",
])


class CalendarError(Exception):
    """Google Calendar did not answer as expected (network, quota, ...)."""


class CalendarDisconnected(CalendarError):
    """The owner removed Nova's access in their Google account: they must connect again."""


def configured():
    return bool(AppConfig.google_client_id and AppConfig.google_client_secret)


def redirect_uri():
    return f"{AppConfig.backend_url}/api/integrations/google/callback"


def auth_url(state):
    """The Google page where the owner allows Nova to use their calendar."""
    params = {
        "client_id": AppConfig.google_client_id,
        "redirect_uri": redirect_uri(),
        "response_type": "code",
        "scope": SCOPES,
        "access_type": "offline",  # a refresh token: Nova books also when the owner is not logged in
        "prompt": "consent",       # Google gives the refresh token only on the consent screen
        "include_granted_scopes": "true",
        "state": state,
    }
    return f"{AUTH_URL}?{urllib.parse.urlencode(params)}"


def connect(code):
    """Exchanges the code from Google's redirect: (the owner's Google email, refresh token)."""
    tokens = _request(TOKEN_URL, form={
        "code": code,
        "client_id": AppConfig.google_client_id,
        "client_secret": AppConfig.google_client_secret,
        "redirect_uri": redirect_uri(),
        "grant_type": "authorization_code",
    })
    if not tokens.get("refresh_token"):
        raise CalendarError("Google did not give Nova lasting access. Try connecting again.")
    granted = {g.rsplit("/", 1)[-1] for g in tokens.get("scope", "").split()}
    # calendar.freebusy: owners who connected before the switch to calendar.events.freebusy
    if "calendar.events" not in granted or not granted & {"calendar.events.freebusy", "calendar.freebusy"}:
        revoke(tokens["refresh_token"])
        raise CalendarError("Allow Nova to see your free times and to add events (both boxes on Google's page).")
    email = _request(USERINFO_URL, token=tokens["access_token"]).get("email", "")
    return email, tokens["refresh_token"]


def revoke(refresh_token):
    """Takes Nova's access back in Google (the owner disconnected). Errors are ignored: we forget the token anyway."""
    try:
        _request(REVOKE_URL, form={"token": refresh_token})
    except CalendarError:
        pass


class GoogleCalendar:
    """The owner's primary Google calendar. Times in and out are naive datetimes in the business's time zone."""

    def __init__(self, refresh_token, timezone):
        self.refresh_token = refresh_token
        self.zone = ZoneInfo(timezone)
        self.timezone = timezone
        self._access_token = None

    def busy(self, start, end):
        """The busy (start, end) periods between `start` and `end`."""
        answer = self._call("POST", "/freeBusy", {
            "timeMin": self._aware(start), "timeMax": self._aware(end),
            "timeZone": self.timezone, "items": [{"id": "primary"}],
        })
        calendar = answer.get("calendars", {}).get("primary", {})
        if calendar.get("errors"):
            raise CalendarError(f"Google Calendar: {calendar['errors'][0].get('reason', 'error')}")
        return [(self._local(b["start"]), self._local(b["end"])) for b in calendar.get("busy", [])]

    def create_event(self, summary, description, start, end):
        """Adds the booking to the calendar. Returns the event id."""
        event = self._call("POST", "/calendars/primary/events", {
            "summary": summary,
            "description": description,
            "start": {"dateTime": start.isoformat(timespec="minutes"), "timeZone": self.timezone},
            "end": {"dateTime": end.isoformat(timespec="minutes"), "timeZone": self.timezone},
        })
        return event["id"]

    def delete_event(self, event_id):
        try:
            self._call("DELETE", f"/calendars/primary/events/{urllib.parse.quote(event_id, safe='')}")
        except CalendarError as err:
            if "410" in str(err) or "404" in str(err) or "deleted" in str(err).lower():
                return  # the owner already deleted it in Google
            raise

    # ---------- helpers ----------

    def _call(self, method, path, body=None):
        if not self._access_token:
            self._access_token = _request(TOKEN_URL, form={
                "client_id": AppConfig.google_client_id,
                "client_secret": AppConfig.google_client_secret,
                "refresh_token": self.refresh_token,
                "grant_type": "refresh_token",
            })["access_token"]
        return _request(CALENDAR_URL + path, json_body=body, token=self._access_token, method=method)

    def _aware(self, local):
        return local.replace(tzinfo=self.zone).isoformat()

    def _local(self, text):
        return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(self.zone).replace(tzinfo=None)


def _request(url, form=None, json_body=None, token=None, method=None):
    headers = {}
    data = None
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    elif json_body is not None:
        data = json.dumps(json_body).encode()
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, data=data, headers=headers, method=method or ("POST" if data else "GET"))
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            raw = response.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as err:
        try:
            info = json.loads(err.read())
        except Exception:
            info = {}
        error = info.get("error")
        if error == "invalid_grant":
            raise CalendarDisconnected("Nova has no access to the calendar any more. Connect Google Calendar again.") from None
        if isinstance(error, dict):
            message = error.get("message") or f"HTTP {err.code}"
        else:
            message = info.get("error_description") or error or ""
        raise CalendarError(f"Google Calendar (HTTP {err.code}): {message}".rstrip(": ")) from None
    except (urllib.error.URLError, TimeoutError) as err:
        raise CalendarError(f"Google Calendar is not reachable: {err}") from None
