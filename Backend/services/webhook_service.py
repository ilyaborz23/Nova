import hashlib
import hmac
import json
import logging
import secrets
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from fastapi import HTTPException
from utils.app_config import AppConfig
from utils.net_safety import UnsafeAddressError, check_public_host
from utils.rate_limit import RateLimiter

logger = logging.getLogger("nova.webhook")

_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="webhook")
_hourly = RateLimiter(120, window=3600)

# A CRM is used for two things only: its busy times, and writing the bookings into it
EVENT_NAMES = {"booking": "booking.created", "booking_cancelled": "booking.cancelled", "availability": "availability.check"}


class WebhookError(Exception):
    pass


def new_secret():
    return "whsec_" + secrets.token_urlsafe(24)


def check_url(url):
    """The address the owner typed, if it is allowed: https, a host name, at most 500 characters.
    Raises WebhookError with a message for the owner."""
    url = (url or "").strip()
    parts = urllib.parse.urlsplit(url)
    if len(url) > 500 or parts.scheme != "https" or not parts.hostname:
        raise WebhookError("The address must start with https:// (Make, Zapier and CRMs give such an address)")
    if parts.username or parts.password:
        raise WebhookError("The address must not contain a user name or password")
    return url


def _check_public_host(host):
    """Only addresses on the internet (SSRF). Checked before every request: a name can start to point elsewhere."""
    try:
        check_public_host(host)
    except UnsafeAddressError as err:
        raise WebhookError(str(err))


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect could lead to a private address: treat it as an error instead of following it."""

    def redirect_request(self, *args, **kwargs):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def signature(secret, body):
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def send(url, secret, event, payload, max_answer=1024):
    """POSTs the JSON payload, signed. Returns the answer's first `max_answer` bytes.
    Raises WebhookError if the receiver did not answer 2xx."""
    url = check_url(url)
    _check_public_host(urllib.parse.urlsplit(url).hostname)
    body = json.dumps(payload, ensure_ascii=False, default=str).encode()
    request = urllib.request.Request(url, data=body, method="POST", headers={
        "Content-Type": "application/json",
        "User-Agent": "Nova-Webhook/1.0",
        "X-Nova-Event": event,
        "X-Nova-Signature": signature(secret, body),
    })
    try:
        with _opener.open(request, timeout=10) as response:
            return response.read(max_answer)
    except urllib.error.HTTPError as err:
        raise WebhookError(f"The address answered HTTP {err.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as err:
        raise WebhookError(f"Could not reach the address: {getattr(err, 'reason', err)}") from None


def payload(business, event, conversation_id, data):
    """What a CRM / Make / Zapier gets. Field names stay stable: receivers map them once."""
    return {
        "event": EVENT_NAMES.get(event, event),
        "sent_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "business": {"id": business["id"], "slug": business["slug"], "name": business["name"]},
        "data": {k: (v.isoformat(timespec="minutes") if isinstance(v, datetime) else v) for k, v in data.items()},
        "conversation_url": (f"{AppConfig.frontend_url}/dashboard/conversations?open={conversation_id}"
                             if conversation_id else None),
    }


def queue(business, event, conversation_id, data, url, secret):
    """Sends in the background: the customer never waits for the CRM. Failures are saved for the owner to see."""
    try:
        _hourly.check(f"business-{business['id']}")
    except HTTPException:
        logger.warning("Business %s reached the hourly webhook limit, skipped a %s", business["id"], event)
        return
    body = payload(business, event, conversation_id, data)
    _executor.submit(_deliver, business["id"], url, secret, body)


def _deliver(business_id, url, secret, body):
    # Imported here: the logic module imports this one
    from logic.integrations_logic import IntegrationsLogic
    from utils.dal import DAL
    error = None
    try:
        send(url, secret, body["event"], body)
    except Exception as err:
        error = str(err)
        logger.error("Webhook of business %s not delivered: %s", business_id, error)
    try:
        dal = DAL()
        try:
            IntegrationsLogic(dal).record_result(business_id, "webhook", error)
        finally:
            dal.close()
    except Exception:
        logger.exception("Could not save the webhook result")
