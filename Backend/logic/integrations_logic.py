import logging
from services import google_calendar_service as google
from services import webhook_service as webhook
from services.google_calendar_service import CalendarError, GoogleCalendar
from utils.secret_box import decrypt, encrypt

logger = logging.getLogger("nova.integrations")


class IntegrationsLogic:
    """A business's connections to other systems: Google Calendar and a webhook (Make / Zapier / a CRM).
    Their secrets are stored encrypted and never sent to the browser, except the owner's own webhook key."""

    def __init__(self, dal):
        self.dal = dal

    def _row(self, business_id, provider):
        return self.dal.get_scalar(
            "SELECT account, secret, last_error, last_error_at, created_at FROM integrations "
            "WHERE business_id = %s AND provider = %s",
            (business_id, provider),
        )

    def overview(self, business_id):
        """What the Integrations page shows."""
        result = {}
        for provider in ("google_calendar", "webhook"):
            row = self._row(business_id, provider)
            result[provider] = {
                "connected": bool(row),
                "account": row["account"] if row else None,
                "last_error": row["last_error"] if row else None,
                "last_error_at": row["last_error_at"] if row else None,
                "connected_at": row["created_at"] if row else None,
            }
        result["google_calendar"]["available"] = google.configured()
        result["webhook"]["available"] = True
        hook = result["webhook"]
        if hook["connected"]:
            hook["secret"] = self.webhook(business_id)[1]  # the owner pastes it into their receiver to check signatures
        return result

    def save(self, business_id, provider, account, secret):
        self.dal.execute(
            "INSERT INTO integrations (business_id, provider, account, secret) VALUES (%s, %s, %s, %s) "
            "ON DUPLICATE KEY UPDATE account = VALUES(account), secret = VALUES(secret), "
            "last_error = NULL, last_error_at = NULL, created_at = NOW()",
            (business_id, provider, account, encrypt(secret)),
        )

    def delete(self, business_id, provider):
        """The stored secret (or None if not connected), and the connection is gone."""
        row = self._row(business_id, provider)
        if not row:
            return None
        self.dal.execute("DELETE FROM integrations WHERE business_id = %s AND provider = %s", (business_id, provider))
        try:
            return decrypt(row["secret"])
        except RuntimeError:
            return None

    def record_result(self, business_id, provider, error=None):
        """Saves the latest failure for the owner, or clears it after a success."""
        if error:
            self.dal.execute(
                "UPDATE integrations SET last_error = %s, last_error_at = NOW() WHERE business_id = %s AND provider = %s",
                (str(error)[:500], business_id, provider),
            )
        else:
            self.dal.execute(
                "UPDATE integrations SET last_error = NULL, last_error_at = NULL "
                "WHERE business_id = %s AND provider = %s AND last_error IS NOT NULL",
                (business_id, provider),
            )

    # ---------- Google Calendar ----------

    def calendar(self, business):
        """The owner's Google calendar, or None if it is not connected (or Google is not set up on this server)."""
        if not google.configured():
            return None
        row = self._row(business["id"], "google_calendar")
        if not row:
            return None
        try:
            return GoogleCalendar(decrypt(row["secret"]), business["timezone"])
        except RuntimeError as err:
            self.record_result(business["id"], "google_calendar", err)
            return None

    def calendar_failed(self, business_id, err):
        """Google did not answer: the bot books nothing (the customer is saved as a lead), the owner sees the error.
        (CalendarDisconnected: the owner took the access away in Google and must connect again.)"""
        logger.error("Google Calendar of business %s: %s", business_id, err)
        self.record_result(business_id, "google_calendar", err)

    def cancel_calendar_event(self, business, booking_id):
        """The owner cancelled a booking: remove its event from Google Calendar too."""
        row = self.dal.get_scalar(
            "SELECT calendar_event_id FROM bookings WHERE id = %s AND business_id = %s", (booking_id, business["id"])
        )
        if not row or not row["calendar_event_id"]:
            return
        calendar = self.calendar(business)
        if not calendar:
            return
        try:
            calendar.delete_event(row["calendar_event_id"])
            self.dal.execute("UPDATE bookings SET calendar_event_id = NULL WHERE id = %s", (booking_id,))
            self.record_result(business["id"], "google_calendar")
        except CalendarError as err:
            self.calendar_failed(business["id"], err)

    # ---------- webhook ----------

    def webhook(self, business_id):
        """(url, signing secret) or None."""
        row = self._row(business_id, "webhook")
        if not row:
            return None
        return row["account"], decrypt(row["secret"])

    # ---------- events ----------

    def emit(self, business, event, conversation_id, notifier, **data):
        """A new lead / booking / request for a person: email the owner and send it to the webhook.
        Never raises: the customer's chat must go on whatever happens here."""
        notifier.notify(business, event, conversation_id, **data)
        try:
            hook = self.webhook(business["id"])
            if hook:
                webhook.queue(business, event, conversation_id, data, *hook)
        except Exception:
            logger.exception("Could not queue the %s webhook", event)
