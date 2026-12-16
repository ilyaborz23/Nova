import pytest
from fastapi import HTTPException
from logic.business_logic import BusinessLogic
from logic.chat_logic import ChatLogic
from models.message_model import NewMessageModel
from routes import public_routes
from services.reply_service import LONG_CHAT_REPLY
from services.notification_service import _html
from utils.app_config import AppConfig


def new_chat(dal, business):
    try:
        return 201, public_routes.create_conversation(business["slug"], dal)
    except HTTPException as err:
        return err.status_code, err.detail


def set_limit(dal, business, limit):
    dal.execute("UPDATE businesses SET monthly_chat_limit = %s WHERE id = %s", (limit, business["id"]))


def test_monthly_limit_warns_at_80_percent_and_stops_at_100(dal, business, notifier):
    set_limit(dal, business, 5)
    statuses = [new_chat(dal, business)[0] for _ in range(7)]
    assert statuses == [201, 201, 201, 201, 201, 403, 403]
    # warned once (the 4th chat reached 80%), told once that the limit is reached
    assert [event for event, _ in notifier.sent] == ["limit_warning", "limit"]


def test_raising_the_limit_opens_the_chat_again(dal, business, notifier):
    set_limit(dal, business, 1)
    assert new_chat(dal, business)[0] == 201
    assert new_chat(dal, business)[0] == 403
    set_limit(dal, business, 10)
    assert new_chat(dal, business)[0] == 201


def test_long_chat_gets_a_fixed_reply_without_gemini(dal, business, chat, monkeypatch):
    monkeypatch.setattr(AppConfig, "chat_message_limit", 2)
    monkeypatch.setattr("services.assistant_service.AssistantService.answer",
                        lambda *a, **k: pytest.fail("Gemini must not be called"))
    for i in range(2):
        ChatLogic(dal).add_message(chat, "user", f"message {i}")
    business = BusinessLogic(dal).get_business(business["id"])
    result = public_routes.send_message(business["slug"], chat, NewMessageModel(content="hello"), dal)
    assert result["assistant_message"]["content"] == LONG_CHAT_REPLY[business["widget_language"]]


def test_conversations_come_in_pages(dal, business):
    logic = ChatLogic(dal)
    ids = {logic.create_conversation(business["id"])["id"] for _ in range(5)}
    first, second = logic.get_conversations(business["id"], 0, 3), logic.get_conversations(business["id"], 3, 3)
    assert len(first) == 3 and len(second) == 2
    assert {c["id"] for c in first + second} == ids


def test_hebrew_email_is_right_to_left_and_escaped():
    body = _html("שלום <b>\nhttps://example.com/a?x=1&y=2", "he")
    assert 'dir="rtl"' in body and "&lt;b&gt;" in body
    assert '<a href="https://example.com/a?x=1&amp;y=2"' in body
