"""The dashboard's inbox: tabs, search, the customer's status and the team's notes."""
from logic.actions_logic import ActionsLogic
from logic.chat_logic import ChatLogic


def test_a_lead_moves_a_new_chat_to_interested(dal, business, chat):
    ActionsLogic(dal).save_lead(business["id"], chat, "Dana Levi", "0501234567")
    row = ChatLogic(dal).get_conversations(business["id"])[0]
    assert row["status"] == "interested"
    assert (row["customer_name"], row["customer_phone"]) == ("Dana Levi", "0501234567")


def test_the_owners_status_is_kept_when_a_lead_comes(dal, business, chat):
    logic = ChatLogic(dal)
    logic.update_conversation(business["id"], chat, status="customer")
    ActionsLogic(dal).save_lead(business["id"], chat, "Dana", "0501234567")
    assert logic.get_details(business["id"], chat)["status"] == "customer"


def test_tabs_and_counts(dal, business, chat):
    logic = ChatLogic(dal)
    other = logic.create_conversation(business["id"])["id"]
    logic.update_conversation(business["id"], other, status="irrelevant")
    logic.mark_waiting(chat)
    assert [c["id"] for c in logic.get_conversations(business["id"], view="irrelevant")] == [other]
    assert [c["id"] for c in logic.get_conversations(business["id"], view="waiting")] == [chat]
    counts = logic.count_views(business["id"])
    assert counts["all"] == 2 and counts["waiting"] == 1 and counts["irrelevant"] == 1 and counts["new"] == 1


def test_search_by_name_or_phone(dal, business, chat):
    logic = ChatLogic(dal)
    logic.create_conversation(business["id"])
    ActionsLogic(dal).save_lead(business["id"], chat, "Yossi Cohen", "052-7654321")
    assert [c["id"] for c in logic.get_conversations(business["id"], query="yossi")] == [chat]
    assert [c["id"] for c in logic.get_conversations(business["id"], query="7654")] == [chat]
    assert logic.get_conversations(business["id"], query="nobody") == []


def test_notes_and_the_last_message(dal, business, chat):
    logic = ChatLogic(dal)
    logic.add_message(chat, "user", "Hi, how much is a haircut?")
    details = logic.update_conversation(business["id"], chat, notes="  Prefers mornings  ")
    assert details["notes"] == "Prefers mornings" and details["message_count"] == 1
    assert logic.get_conversations(business["id"])[0]["last_message"] == "Hi, how much is a haircut?"
    assert logic.update_conversation(business["id"], chat, notes="")["notes"] is None


def test_another_business_cannot_change_the_chat(dal, business, chat):
    logic = ChatLogic(dal)
    assert logic.update_conversation(business["id"] + 999999, chat, status="customer") is None
    assert logic.get_details(business["id"], chat)["status"] == "new"
