import math
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from utils.plans import plan_of


class ChatLimitError(Exception):
    def __init__(self, first_time):
        super().__init__("monthly chat limit reached")
        self.first_time = first_time  # the first refusal this month: email the owner


class UsageLogic:
    """How many customer chats a business started this calendar month, and its limit.

    The month is the business's own (its time zone), so a chat at 01:00 on the 1st in Israel
    already counts toward the new month."""

    def __init__(self, dal):
        self.dal = dal

    @staticmethod
    def _month(business):
        """(the month's first moment in UTC, without a time zone; the month as '2026-12')"""
        try:
            zone = ZoneInfo(business.get("timezone") or "Asia/Jerusalem")
        except Exception:
            zone = ZoneInfo("Asia/Jerusalem")
        local = datetime.now(zone)
        start = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        return start.astimezone(timezone.utc).replace(tzinfo=None), local.strftime("%Y-%m")

    @staticmethod
    def limit(business):
        """The admin's own limit for this business, else its plan's (300 / 1000 / 3000)."""
        return plan_of(business)["chats"]

    def usage(self, business):
        """{"month": "2026-12", "conversations": 37, "limit": 300}"""
        start_utc, month = self._month(business)
        # created_at is in the DB server's clock: shift the UTC start by the server's offset from UTC
        row = self.dal.get_scalar(
            "SELECT COUNT(*) AS n FROM conversations WHERE business_id = %s "
            "AND created_at >= %s + INTERVAL TIMESTAMPDIFF(MINUTE, UTC_TIMESTAMP(), NOW()) MINUTE",
            (business["id"], start_utc),
        )
        return {"month": month, "conversations": row["n"], "limit": self.limit(business)}

    def _mark_month(self, business_id, column, month):
        """Writes `month` into `column` unless it is there already. True only for the first caller of the month."""
        return bool(self.dal.execute(
            f"UPDATE businesses SET {column} = %s WHERE id = %s AND ({column} IS NULL OR {column} != %s)",
            (month, business_id, month),
        ))

    def check_new_chat(self, business):
        """Raises ChatLimitError if the business used up this month's chats
        (its `first_time` is True only once a month, so the owner is emailed once).
        Otherwise returns True if this new chat reaches 80% of the limit for the first time this month."""
        usage = self.usage(business)
        if usage["conversations"] >= usage["limit"]:
            raise ChatLimitError(self._mark_month(business["id"], "limit_notified_month", usage["month"]))
        if usage["conversations"] + 1 >= math.ceil(usage["limit"] * 0.8):
            return self._mark_month(business["id"], "limit_warned_month", usage["month"])
        return False
