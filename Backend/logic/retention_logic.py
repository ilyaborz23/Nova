import logging
import threading
import time
from utils.app_config import AppConfig
from services.channel_service import daily_upkeep
from utils.dal import DAL

logger = logging.getLogger("nova")


class RetentionLogic:
    """Old chats are deleted: no personal data is kept longer than the business needs it.
    Leads and bookings stay (their link to the chat becomes empty)."""

    def __init__(self, dal):
        self.dal = dal

    def delete_old_conversations(self, days=None, batch=500):
        """Deletes chats with no message for `days` days (by default CHAT_RETENTION_DAYS). Returns how many."""
        days = AppConfig.chat_retention_days if days is None else days
        if days <= 0:
            return 0  # 0 = keep chats forever
        deleted = 0
        while True:
            rows = self.dal.get_table(
                "SELECT c.id FROM conversations c "
                "WHERE c.created_at < UTC_TIMESTAMP() - INTERVAL %s DAY "
                "AND NOT EXISTS (SELECT 1 FROM messages m WHERE m.conversation_id = c.id "
                "                AND m.created_at >= UTC_TIMESTAMP() - INTERVAL %s DAY) "
                "LIMIT %s", (days, days, batch))
            if not rows:
                return deleted
            ids = [r["id"] for r in rows]
            marks = ", ".join(["%s"] * len(ids))
            # Messages go with their chat (ON DELETE CASCADE)
            self.dal.execute(f"DELETE FROM conversations WHERE id IN ({marks})", ids)
            deleted += len(ids)


def start_retention_job(every_hours=24):
    """Runs the cleanup once after the server starts, then once a day."""
    def run():
        while True:
            dal = DAL(pooled=False)
            try:
                count = RetentionLogic(dal).delete_old_conversations()
                if count:
                    logger.info("Deleted %s chats older than %s days", count, AppConfig.chat_retention_days)
            except Exception:
                logger.exception("Could not delete old chats")
            try:
                daily_upkeep(dal)
            except Exception:
                logger.exception("Could not do the daily work of the channels")
            finally:
                dal.close()
            time.sleep(every_hours * 3600)
    threading.Thread(target=run, daemon=True, name="chat-retention").start()
