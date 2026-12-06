import uuid
from utils.app_config import AppConfig


class ChatLogic:
    """Conversations and messages. Every query is limited to one business."""

    def __init__(self, dal):
        self.dal = dal

    def create_conversation(self, business_id):
        conversation_id = str(uuid.uuid4())
        self.dal.execute(
            "INSERT INTO conversations (id, business_id) VALUES (%s, %s)", (conversation_id, business_id)
        )
        return self.get_conversation(business_id, conversation_id)

    def get_conversations(self, business_id):
        """The business's conversations, newest first, with their message count."""
        return self.dal.get_table(
            "SELECT c.id, c.title, c.created_at, COUNT(m.id) AS message_count "
            "FROM conversations c LEFT JOIN messages m ON m.conversation_id = c.id "
            "WHERE c.business_id = %s GROUP BY c.id ORDER BY c.created_at DESC LIMIT 200",
            (business_id,),
        )

    def get_conversation(self, business_id, conversation_id):
        return self.dal.get_scalar(
            "SELECT id, title, created_at FROM conversations WHERE id = %s AND business_id = %s",
            (conversation_id, business_id),
        )

    def get_messages(self, conversation_id):
        return self.dal.get_table(
            "SELECT id, conversation_id, role, content, created_at "
            "FROM messages WHERE conversation_id = %s ORDER BY id",
            (conversation_id,),
        )

    def get_history(self, conversation_id, limit=AppConfig.history_limit):
        """The latest `limit` messages as {role, content} for the LLM (sliding window).

        Only the newest messages are read and sent, so a long chat does not
        cost more tokens with every new message. The full chat stays in the DB.
        """
        history = self.dal.get_table(
            "SELECT role, content FROM ("
            "  SELECT id, role, content FROM messages"
            "  WHERE conversation_id = %s ORDER BY id DESC LIMIT %s"
            ") AS latest ORDER BY id",
            (conversation_id, limit),
        )
        # Gemini expects the history to start with a user message
        while history and history[0]["role"] != "user":
            history.pop(0)
        return history

    def add_message(self, conversation_id, role, content):
        message_id = self.dal.execute(
            "INSERT INTO messages (conversation_id, role, content) VALUES (%s, %s, %s)",
            (conversation_id, role, content),
        )
        return self.dal.get_scalar(
            "SELECT id, conversation_id, role, content, created_at FROM messages WHERE id = %s",
            (message_id,),
        )

    def set_title_if_new(self, conversation_id, first_message):
        title = first_message.strip().replace("\n", " ")[:60]
        self.dal.execute(
            "UPDATE conversations SET title = %s WHERE id = %s AND title = 'New chat'",
            (title, conversation_id),
        )
