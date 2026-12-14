from logic.chat_logic import ChatLogic
from logic.retention_logic import RetentionLogic


def test_old_chats_are_deleted_and_leads_stay(dal, business):
    chat = ChatLogic(dal)
    old = chat.create_conversation(business["id"])["id"]
    recent = chat.create_conversation(business["id"])["id"]
    chat.add_message(old, "user", "hello a year ago")
    chat.add_message(recent, "user", "hello today")
    # The old chat started long ago, but an old chat that got a new message stays
    dal.execute("UPDATE conversations SET created_at = UTC_TIMESTAMP() - INTERVAL 400 DAY WHERE id IN (%s, %s)",
                (old, recent))
    dal.execute("UPDATE messages SET created_at = UTC_TIMESTAMP() - INTERVAL 400 DAY WHERE conversation_id = %s",
                (old,))
    lead = dal.execute("INSERT INTO leads (business_id, conversation_id, name, phone) VALUES (%s, %s, 'Dana', '050')",
                       (business["id"], old))

    assert RetentionLogic(dal).delete_old_conversations(days=365) >= 1

    left = {r["id"] for r in dal.get_table("SELECT id FROM conversations WHERE business_id = %s", (business["id"],))}
    assert left == {recent}
    assert dal.get_table("SELECT conversation_id FROM leads WHERE id = %s", (lead,)) == [{"conversation_id": None}]


def test_zero_days_keeps_everything(dal, business):
    assert RetentionLogic(dal).delete_old_conversations(days=0) == 0
