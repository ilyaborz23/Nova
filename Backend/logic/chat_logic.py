import json
import uuid
from utils.app_config import AppConfig


# A WhatsApp customer's id is their number (unless they hide it behind a username)
CHANNEL_PHONE = "IF(channel = 'whatsapp' AND channel_user REGEXP '^[0-9]+$', CONCAT('+', channel_user), NULL)"


def _with_cards(message):
    """`cards` is stored as JSON text: the API gives a list (or null)."""
    if message and message.get("cards"):
        try:
            message["cards"] = json.loads(message["cards"])
        except ValueError:
            message["cards"] = None
    return message


def _describe_cards(cards):
    """What a message showed besides its text, in words, for the bot's history."""
    lines = []
    for card in cards or []:
        if card.get("type") == "products":
            items = ", ".join(f"#{p['id']} {p['title']}" for p in card.get("items", []))
            lines.append(f"[Shown to the customer as product cards: {items}]")
        elif card.get("type") == "choices":
            options = " | ".join(o["label"] for o in card.get("options", []))
            lines.append(f"[Asked with answer buttons: {card.get('question', '')} - {options}]")
    return "\n".join(lines)


class ChatLogic:
    """Conversations and messages. Every query is limited to one business."""

    def __init__(self, dal):
        self.dal = dal

    def create_conversation(self, business_id, channel="site", channel_user=None, channel_name=None):
        """`channel_user`: the customer's id there (a WhatsApp number, an Instagram id); empty on the site."""
        conversation_id = str(uuid.uuid4())
        self.dal.execute(
            "INSERT INTO conversations (id, business_id, channel, channel_user, channel_name) VALUES (%s, %s, %s, %s, %s)",
            (conversation_id, business_id, channel, channel_user, (channel_name or "").strip()[:100] or None),
        )
        return self.get_conversation(business_id, conversation_id)

    # The inbox's tabs: all chats, those waiting for a person, and the owner's statuses
    VIEWS = ("all", "waiting", "new", "interested", "customer", "irrelevant")
    STATUSES = ("new", "interested", "customer", "irrelevant")

    @staticmethod
    def _filter(view, query):
        """(SQL condition, its params) for a tab and a search: the customer's name or phone, or the chat's title."""
        sql, params = "", []
        if view == "waiting":
            sql += " AND c.needs_human = 1"
        elif view in ChatLogic.STATUSES:
            sql += " AND c.status = %s"
            params.append(view)
        query = (query or "").strip()
        if query:
            like = f"%{query}%"
            sql += (" AND (c.title LIKE %s OR c.channel_name LIKE %s OR c.channel_user LIKE %s"
                    " OR EXISTS (SELECT 1 FROM leads l WHERE l.conversation_id = c.id AND (l.name LIKE %s OR l.phone LIKE %s))"
                    " OR EXISTS (SELECT 1 FROM bookings b WHERE b.conversation_id = c.id AND (b.name LIKE %s OR b.phone LIKE %s)))")
            params += [like] * 7
        return sql, params

    def get_conversations(self, business_id, offset=0, limit=50, view="all", query=""):
        """One page of the business's inbox: each chat with its status, the customer's name and phone (from a lead
        or a booking), the last message and its time. Chats waiting for a person come first, then the newest."""
        where, params = self._filter(view, query)
        return self.dal.get_table(
            "SELECT c.id, c.title, c.channel, c.mode, c.needs_human, c.status, c.created_at, "
            "  (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.id) AS message_count, "
            "  (SELECT MAX(m.created_at) FROM messages m WHERE m.conversation_id = c.id) AS last_message_at, "
            "  (SELECT m.content FROM messages m WHERE m.conversation_id = c.id ORDER BY m.id DESC LIMIT 1) AS last_message, "
            "  COALESCE((SELECT l.name FROM leads l WHERE l.conversation_id = c.id ORDER BY l.id DESC LIMIT 1), "
            "           (SELECT b.name FROM bookings b WHERE b.conversation_id = c.id ORDER BY b.id DESC LIMIT 1), c.channel_name) AS customer_name, "
            "  COALESCE((SELECT l.phone FROM leads l WHERE l.conversation_id = c.id ORDER BY l.id DESC LIMIT 1), "
            "           (SELECT b.phone FROM bookings b WHERE b.conversation_id = c.id ORDER BY b.id DESC LIMIT 1), " + CHANNEL_PHONE + ") AS customer_phone, "
            "  EXISTS (SELECT 1 FROM bookings b WHERE b.conversation_id = c.id AND b.status <> 'cancelled') AS has_booking "
            "FROM conversations c WHERE c.business_id = %s" + where + " "
            "ORDER BY c.needs_human DESC, COALESCE(last_message_at, c.created_at) DESC, c.id LIMIT %s OFFSET %s",
            (business_id, *params, limit, offset),
        )

    def count_views(self, business_id):
        """How many chats each inbox tab has: {"all": 14, "waiting": 1, "new": 9, "interested": 3, ...}"""
        row = self.dal.get_scalar(
            "SELECT COUNT(*) AS `all`, COALESCE(SUM(needs_human = 1), 0) AS waiting, "
            "COALESCE(SUM(status = 'new'), 0) AS `new`, COALESCE(SUM(status = 'interested'), 0) AS interested, "
            "COALESCE(SUM(status = 'customer'), 0) AS customer, COALESCE(SUM(status = 'irrelevant'), 0) AS irrelevant "
            "FROM conversations WHERE business_id = %s",
            (business_id,),
        )
        return {k: int(v or 0) for k, v in row.items()}

    def get_details(self, business_id, conversation_id):
        """The inbox's side panel: the chat, the customer's leads and bookings from it, and the team's notes."""
        conversation = self.dal.get_scalar(
            "SELECT id, title, channel, channel_name, " + CHANNEL_PHONE + " AS channel_phone, "
            "mode, needs_human, status, notes, created_at, "
            "(SELECT COUNT(*) FROM messages m WHERE m.conversation_id = conversations.id) AS message_count "
            "FROM conversations WHERE id = %s AND business_id = %s",
            (conversation_id, business_id),
        )
        if not conversation:
            return None
        conversation["leads"] = self.dal.get_table(
            "SELECT id, name, phone, note, created_at FROM leads WHERE conversation_id = %s ORDER BY id DESC",
            (conversation_id,),
        )
        conversation["bookings"] = self.dal.get_table(
            "SELECT id, name, phone, service, starts_at, status FROM bookings WHERE conversation_id = %s "
            "ORDER BY starts_at DESC",
            (conversation_id,),
        )
        return conversation

    def update_conversation(self, business_id, conversation_id, status=None, notes=None):
        """The owner changes the status or the notes (None = keep). Returns the details."""
        if status is not None:
            self.dal.execute("UPDATE conversations SET status = %s WHERE id = %s AND business_id = %s",
                             (status, conversation_id, business_id))
        if notes is not None:
            self.dal.execute("UPDATE conversations SET notes = %s WHERE id = %s AND business_id = %s",
                             (notes.strip() or None, conversation_id, business_id))
        return self.get_details(business_id, conversation_id)

    def count_conversations(self, business_id):
        return self.dal.get_scalar(
            "SELECT COUNT(*) AS n FROM conversations WHERE business_id = %s", (business_id,)
        )["n"]

    def get_conversation(self, business_id, conversation_id):
        return self.dal.get_scalar(
            "SELECT id, title, channel, channel_user, mode, needs_human, status, created_at "
            "FROM conversations WHERE id = %s AND business_id = %s",
            (conversation_id, business_id),
        )

    def get_messages(self, conversation_id, after_id=0):
        """All messages, or only those newer than `after_id` (the chat asks for new ones every few seconds)."""
        return [_with_cards(m) for m in self.dal.get_table(
            "SELECT id, conversation_id, role, content, cards, created_at "
            "FROM messages WHERE conversation_id = %s AND id > %s ORDER BY id",
            (conversation_id, after_id),
        )]

    # ---------- human handoff ----------

    def hand_to_human(self, conversation_id, requested_by_customer):
        """A person from the business answers from now on; the bot stays silent.
        `requested_by_customer` marks the chat as waiting for the owner."""
        self.dal.execute(
            "UPDATE conversations SET mode = 'human', human_since = NOW(), "
            "needs_human = needs_human OR %s WHERE id = %s",
            (bool(requested_by_customer), conversation_id),
        )

    def hand_to_bot(self, conversation_id):
        self.dal.execute(
            "UPDATE conversations SET mode = 'bot', needs_human = 0, human_since = NULL WHERE id = %s",
            (conversation_id,),
        )

    def add_owner_message(self, conversation_id, content):
        """The owner writes to the customer: the conversation is theirs and no longer waits."""
        self.dal.execute(
            "UPDATE conversations SET mode = 'human', needs_human = 0, human_since = NOW() WHERE id = %s",
            (conversation_id,),
        )
        return self.add_message(conversation_id, "owner", content)

    def customer_waiting_seconds(self, conversation_id):
        """In human mode: how long the customer has been waiting for a person, in seconds -
        since their first message after the handoff or after the owner's last answer.
        None if they are not waiting (no new message from them)."""
        row = self.dal.get_scalar(
            "SELECT TIMESTAMPDIFF(SECOND, MIN(m.created_at), NOW()) AS seconds "
            "FROM conversations c JOIN messages m ON m.conversation_id = c.id "
            "WHERE c.id = %s AND c.mode = 'human' AND m.role = 'user' AND m.created_at > GREATEST(c.human_since, "
            "  COALESCE((SELECT MAX(o.created_at) FROM messages o "
            "            WHERE o.conversation_id = c.id AND o.role = 'owner'), c.human_since))",
            (conversation_id,),
        )
        return row["seconds"] if row else None

    def mark_waiting(self, conversation_id):
        """The customer wrote while a person handles the chat: show it to the owner as waiting."""
        self.dal.execute("UPDATE conversations SET needs_human = 1 WHERE id = %s", (conversation_id,))

    def resume_bot_after_timeout(self, conversation_id):
        """Nobody answered in time: the bot takes the chat back, but it still waits for the owner."""
        self.dal.execute(
            "UPDATE conversations SET mode = 'bot', human_since = NULL WHERE id = %s", (conversation_id,)
        )

    def get_history(self, conversation_id, limit=AppConfig.history_limit):
        """The latest `limit` messages as {role, content} for the LLM (sliding window).

        Only the newest messages are read and sent, so a long chat does not
        cost more tokens with every new message. The full chat stays in the DB.
        """
        history = self.dal.get_table(
            "SELECT role, content, cards FROM ("
            "  SELECT id, role, content, cards FROM messages"
            "  WHERE conversation_id = %s ORDER BY id DESC LIMIT %s"
            ") AS latest ORDER BY id",
            (conversation_id, limit),
        )
        # The bot must remember what it showed besides text (cards, buttons)
        for m in history:
            shown = _describe_cards(_with_cards(m).pop("cards", None))
            m["content"] = "\n".join(x for x in (m["content"], shown) if x)
        history = [m for m in history if m["content"]]
        # For the bot, what a person from the business wrote is the business's side of the chat
        for m in history:
            if m["role"] == "owner":
                m["role"] = "assistant"
                m["content"] = f"[A team member wrote:] {m['content']}"
        # Gemini expects the history to start with a user message
        while history and history[0]["role"] != "user":
            history.pop(0)
        return history

    def count_customer_messages(self, conversation_id):
        return self.dal.get_scalar(
            "SELECT COUNT(*) AS n FROM messages WHERE conversation_id = %s AND role = 'user'", (conversation_id,)
        )["n"]

    def add_message(self, conversation_id, role, content, cards=None):
        """`cards`: what an assistant message shows besides its text (product cards, answer buttons)."""
        message_id = self.dal.execute(
            "INSERT INTO messages (conversation_id, role, content, cards) VALUES (%s, %s, %s, %s)",
            (conversation_id, role, content, json.dumps(cards, ensure_ascii=False) if cards else None),
        )
        return _with_cards(self.dal.get_scalar(
            "SELECT id, conversation_id, role, content, cards, created_at FROM messages WHERE id = %s",
            (message_id,),
        ))

    def set_title_if_new(self, conversation_id, first_message):
        title = first_message.strip().replace("\n", " ")[:60]
        self.dal.execute(
            "UPDATE conversations SET title = %s WHERE id = %s AND title = 'New chat'",
            (title, conversation_id),
        )
