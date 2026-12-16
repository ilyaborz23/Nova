"""The busy times of the business's CRM. Every CRM has its own API, so Nova asks one address the owner gives
(a Make scenario with a "Webhook response", or the CRM developer's own endpoint) and gets a list of busy periods."""
import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from services import webhook_service as webhook
from services.google_calendar_service import CalendarError

MAX_ANSWER = 500_000
WRONG_ANSWER = 'The address must answer with JSON like {"busy": [{"start": "2026-12-17T14:00", "end": "2026-12-17T14:30"}]}'


class CrmSlots:
    """Like GoogleCalendar.busy: times in and out are naive datetimes in the business's time zone."""

    def __init__(self, business, url, secret):
        self.business, self.url, self.secret = business, url, secret
        self.zone = ZoneInfo(business["timezone"])

    def busy(self, start, end):
        """The busy (start, end) periods between `start` and `end`. Raises CalendarError when the CRM did not
        answer, or answered something else: then nothing may be booked, the time could be taken."""
        question = webhook.payload(self.business, "availability", None, {
            "from": start, "to": end, "timezone": self.business["timezone"]})
        try:
            answer = webhook.send(self.url, self.secret, question["event"], question, MAX_ANSWER)
        except webhook.WebhookError as err:
            raise CalendarError(f"CRM: {err}") from None
        try:
            rows = json.loads(answer)["busy"]
            if not isinstance(rows, list):
                raise TypeError()
            periods = [(self._local(r["start"]), self._local(r["end"])) for r in rows]
        except (ValueError, KeyError, TypeError, AttributeError):
            raise CalendarError(f"CRM: {WRONG_ANSWER}") from None
        return [(s, e) for s, e in periods if s < end and e > start]

    def check(self):
        """Asks about tomorrow: how many busy periods it has. Raises CalendarError."""
        day = datetime.now(self.zone).replace(tzinfo=None, hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
        return len(self.busy(day, day + timedelta(days=1)))

    def _local(self, text):
        """"2026-12-17T14:00" is the business's time; with an offset (or Z) it is converted."""
        moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
        return moment.astimezone(self.zone).replace(tzinfo=None) if moment.tzinfo else moment
