import logging
from services import google_calendar_service as google
from services import webhook_service as webhook
from services.crm_slots_service import CrmSlots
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
        for provider in ("google_calendar", "webhook", "availability"):
            row = self._row(business_id, provider)
            result[provider] = {
                "connected": bool(row),
                "account": row["account"] if row else None,
                "last_error": row["last_error"] if row else None,
                "last_error_at": row["last_error_at"] if row else None,
                "connected_at": row["created_at"] if row else None,
            }
        result["google_calendar"]["available"] = google.configured()
        for provider in ("webhook", "availability"):
            hook = result[provider]
            hook["available"] = True
            if hook["connected"]:  # the owner pastes the key into their receiver to check signatures
                hook["secret"] = self.webhook(business_id, provider)[1]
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

    def crm_slots(self, business):
        """The busy times of the owner's CRM, or None if it is not connected."""
        try:
            hook = self.webhook(business["id"], "availability")
        except RuntimeError as err:
            self.record_result(business["id"], "availability", err)
            return None
        return CrmSlots(business, *hook) if hook else None

    def busy_sources(self, business):
        """Everything outside Nova that knows the owner's busy times: [(provider, source with .busy(start, end))]"""
        sources = [("google_calendar", self.calendar(business)), ("availability", self.crm_slots(business))]
        return [(provider, source) for provider, source in sources if source]

    def busy_periods(self, business, sources, start, end):
        """The busy periods of all `sources` together. If one does not answer, the owner sees why on the Integrations
        page and CalendarError goes on: nothing may be booked blind."""
        periods = []
        for provider, source in sources:
            try:
                periods += source.busy(start, end)
            except CalendarError as err:
                self.calendar_failed(business["id"], err, provider)
                raise
            if provider == "availability":
                self.record_result(business["id"], provider)
        return periods

    def calendar_failed(self, business_id, err, provider="google_calendar"):
        """Google (or the CRM) did not answer: the bot books nothing (the customer is saved as a lead), the owner sees the error.
        (CalendarDisconnected: the owner took the access away in Google and must connect again.)"""
        logger.error("%s of business %s: %s", provider, business_id, err)
        self.record_result(business_id, provider, err)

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

    def webhook(self, business_id, provider="webhook"):
        """(url, signing secret) or None. provider="availability": the address that tells the CRM's busy times."""
        row = self._row(business_id, provider)
        if not row:
            return None
        return row["account"], decrypt(row["secret"])

    # ---------- events ----------

    def emit(self, business, event, conversation_id, notifier, **data):
        """A new lead / booking / request for a person: email the owner. Only bookings also go to the CRM.
        Never raises: the customer's chat must go on whatever happens here."""
        notifier.notify(business, event, conversation_id, **data)
        if event == "booking":
            self.send_webhook(business, event, conversation_id, **data)

    def send_webhook(self, business, event, conversation_id, **data):
        """Only to the CRM, without an email to the owner. Never raises."""
        try:
            hook = self.webhook(business["id"])
            if hook:
                webhook.queue(business, event, conversation_id, data, *hook)
        except Exception:
            logger.exception("Could not queue the %s webhook", event)
