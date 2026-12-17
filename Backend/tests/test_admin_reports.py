from logic.actions_logic import ActionsLogic
from logic.admin_logic import AdminLogic


def test_admin_reports(dal, business, chat):
    admin = AdminLogic(dal)
    before = admin.get_stats()["converted_chats"]
    actions = ActionsLogic(dal)
    for phone in ("0501234567", "0501234568"):
        actions.save_lead(business["id"], chat, "Dana", phone, "Call back")
    dal.execute(
        "INSERT INTO integrations (business_id, provider, secret, last_error) "
        "VALUES (%s, 'webhook', 'private', 'private error')", (business["id"],))
    stats = admin.get_stats()
    assert stats["converted_chats"] == before + 1
    connections = [c for c in stats["connections"] if c["business_id"] == business["id"]]
    assert connections == [{"business_id": business["id"], "provider": "webhook", "failed": 1}]
    row = next(b for b in admin.get_businesses() if b["id"] == business["id"])
    assert row["messages_30d"] == 0
