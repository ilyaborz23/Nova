from mysql.connector import IntegrityError
from utils.app_config import AppConfig
from utils.secret_box import decrypt, encrypt


class ChannelTakenError(Exception):
    """This number / Instagram account already belongs to another Nova business."""


class ChannelLogic:
    """A business's WhatsApp number and Instagram account, and the customers' chats there.
    The access tokens are stored encrypted and never sent to the browser."""

    CHANNELS = ("whatsapp", "instagram")

    def __init__(self, dal):
        self.dal = dal

    # ---------- connections ----------

    def overview(self, business_id):
        """{"whatsapp": {"connected", "account", "last_error", ...}, "instagram": {...}}"""
        rows = {r["channel"]: r for r in self.dal.get_table(
            "SELECT channel, account, token_expires_at, last_error, last_error_at, created_at FROM channels WHERE business_id = %s",
            (business_id,))}
        return {c: {
            "connected": c in rows,
            "account": rows.get(c, {}).get("account"),
            "last_error": rows.get(c, {}).get("last_error"),
            "last_error_at": rows.get(c, {}).get("last_error_at"),
            "connected_at": rows.get(c, {}).get("created_at"),
            # Instagram's is renewed by itself; a WhatsApp one that ends must be connected again
            "expires_at": rows.get(c, {}).get("token_expires_at"),
        } for c in self.CHANNELS}

    def taken(self, business_id, channel, external_id):
        row = self.find(channel, external_id)
        return bool(row) and row["business_id"] != business_id

    def save(self, business_id, channel, external_id, account, token, expires_at=None):
        """Connects, or replaces the business's connection of this channel."""
        if self.taken(business_id, channel, external_id):
            raise ChannelTakenError()
        try:
            with self.dal.transaction():
                self.dal.execute("DELETE FROM channels WHERE business_id = %s AND channel = %s", (business_id, channel))
                self.dal.execute(
                    "INSERT INTO channels (business_id, channel, external_id, account, secret, token_expires_at) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (business_id, channel, external_id, account, encrypt(token), expires_at))
        except IntegrityError:
            raise ChannelTakenError()

    def delete(self, business_id, channel):
        self.dal.execute("DELETE FROM channels WHERE business_id = %s AND channel = %s", (business_id, channel))

    def find(self, channel, external_id):
        """Whose number / account a message came to."""
        return self.dal.get_scalar(
            "SELECT id, business_id, channel, external_id, secret FROM channels WHERE channel = %s AND external_id = %s",
            (channel, external_id))

    def of_business(self, business_id, channel):
        return self.dal.get_scalar(
            "SELECT id, business_id, channel, external_id, secret FROM channels WHERE business_id = %s AND channel = %s",
            (business_id, channel))

    @staticmethod
    def token(connection):
        return decrypt(connection["secret"])

    def record_result(self, connection_id, error=None):
        """Saves the latest failure for the owner, or clears it after a success."""
        if error:
            self.dal.execute("UPDATE channels SET last_error = %s, last_error_at = NOW() WHERE id = %s",
                             (str(error)[:500], connection_id))
        else:
            self.dal.execute("UPDATE channels SET last_error = NULL, last_error_at = NULL "
                             "WHERE id = %s AND last_error IS NOT NULL", (connection_id,))

    def expiring(self, days=30):
        return self.dal.get_table(
            "SELECT id, business_id, channel, external_id, secret FROM channels "
            "WHERE channel = 'instagram' AND token_expires_at < UTC_TIMESTAMP() + INTERVAL %s DAY", (days,))

    def set_token(self, connection_id, token, expires_at):
        self.dal.execute("UPDATE channels SET secret = %s, token_expires_at = %s WHERE id = %s",
                         (encrypt(token), expires_at, connection_id))

    # ---------- messages ----------

    def claim(self, message_id):
        """True the first time this message is seen. Meta sends a message again when it got no answer in time."""
        return self.dal.execute("INSERT IGNORE INTO channel_messages (message_id) VALUES (%s)",
                                (message_id[:255],)) > 0

    def forget_old_ids(self):
        """Meta repeats a message for up to 36 hours: older ids are not needed."""
        self.dal.execute("DELETE FROM channel_messages WHERE created_at < NOW() - INTERVAL 7 DAY")

    def current_conversation(self, business_id, channel, user):
        """The id of the customer's chat that goes on, or None: a new one starts after 24 quiet hours, or when the
        bot already answered as many messages in it as one chat allows."""
        row = self.dal.get_scalar(
            "SELECT c.id, c.mode, MAX(m.id) AS last_id, SUM(m.role = 'user') AS sent "
            "FROM conversations c JOIN messages m ON m.conversation_id = c.id "
            "WHERE c.business_id = %s AND c.channel = %s AND c.channel_user = %s GROUP BY c.id, c.mode "
            "HAVING MAX(m.created_at) > NOW() - INTERVAL 24 HOUR ORDER BY last_id DESC LIMIT 1",
            (business_id, channel, user))
        if not row or (row["mode"] == "bot" and row["sent"] >= AppConfig.chat_message_limit):
            return None
        return row["id"]

    def can_write(self, business_id, channel, user):
        """Meta's rule: a business may write freely only within 24 hours of the customer's latest message."""
        return bool(self.dal.get_scalar(
            "SELECT 1 AS ok FROM conversations c JOIN messages m ON m.conversation_id = c.id "
            "WHERE c.business_id = %s AND c.channel = %s AND c.channel_user = %s AND m.role = 'user' "
            "AND m.created_at > NOW() - INTERVAL 24 HOUR LIMIT 1", (business_id, channel, user)))
