"""Free times from a CRM, and telling the customer that the owner cancelled."""
import json
from datetime import datetime, timedelta
import pytest
from fastapi import HTTPException
from logic.actions_logic import ActionsLogic
from logic.business_logic import BusinessLogic
from logic.chat_logic import ChatLogic
from logic.integrations_logic import IntegrationsLogic
from models.business_models import BookingStatusModel
from routes.business_routes import set_booking_status
from services import channel_service, webhook_service
from services.crm_slots_service import CrmSlots
from services.google_calendar_service import CalendarError
from tests.test_bookings import H, start, tools  # noqa: F401 (start is a fixture)
from tests.test_channels import USER, account, connect, message, sent  # noqa: F401 (account, sent are fixtures)

ISRAEL = {"id": 1, "slug": "s", "name": "n", "timezone": "Asia/Jerusalem"}
DAY = datetime(2026, 12, 17)


def crm(monkeypatch, answer):
    asked = []

    def send(url, secret, event, payload, max_answer=1024):
        asked.append(payload)
        if isinstance(answer, Exception):
            raise answer
        return answer if isinstance(answer, bytes) else json.dumps(answer).encode()
    monkeypatch.setattr(webhook_service, "send", send)
    return CrmSlots(ISRAEL, "https://crm.example.com", "key"), asked


def test_busy_times_of_the_crm(monkeypatch):
    slots, asked = crm(monkeypatch, {"busy": [
        {"start": "2026-12-17T14:00", "end": "2026-12-17T14:30"},
        {"start": "2026-12-17T08:00:00Z", "end": "2026-12-17T08:30:00Z"},  # 10:00 in Israel
        {"start": "2026-12-19T10:00", "end": "2026-12-19T11:00"}]})  # another day: left out
    assert slots.busy(DAY, DAY + timedelta(days=1)) == [
        (datetime(2026, 12, 17, 14), datetime(2026, 12, 17, 14, 30)),
        (datetime(2026, 12, 17, 10), datetime(2026, 12, 17, 10, 30))]
    assert asked[0]["event"] == "availability.check"
    assert asked[0]["data"] == {"from": "2026-12-17T00:00", "to": "2026-12-18T00:00", "timezone": "Asia/Jerusalem"}


@pytest.mark.parametrize("answer", [b"Accepted", b"", {}, {"busy": None}, {"busy": [{"start": "tomorrow", "end": "x"}]},
                                    {"busy": ["14:00"]}, [], webhook_service.WebhookError("HTTP 500")])
def test_an_unclear_answer_is_never_free(monkeypatch, answer):
    slots, _ = crm(monkeypatch, answer)
    with pytest.raises(CalendarError):
        slots.busy(DAY, DAY + timedelta(days=1))


class FakeCrm:
    def __init__(self, *periods, down=False):
        self.periods, self.down = periods, down

    def busy(self, begin, end):
        if self.down:
            raise CalendarError("CRM is down")
        return list(self.periods)


def book(t, start):  # noqa: F811
    return t["book_appointment"](name="Dana", phone="0501234567", service="Haircut",
                                 date_time=start.isoformat(timespec="minutes"))


def test_the_bot_does_not_book_a_time_busy_in_the_crm(dal, business, chat, notifier, monkeypatch, start):  # noqa: F811
    t = tools(dal, business, chat, notifier, monkeypatch, crm=FakeCrm((start, start + H)))
    assert book(t, start)["ok"] is False and ActionsLogic(dal).get_bookings(business["id"]) == []
    assert f"{start:%H:%M}-{start + H:%H:%M}" in t["check_availability"](date=start.date().isoformat())["busy"]
    assert book(t, start + 2 * H)["ok"] is True


def test_a_silent_crm_means_a_lead_and_no_booking(dal, business, chat, notifier, monkeypatch, start):  # noqa: F811
    t = tools(dal, business, chat, notifier, monkeypatch, crm=FakeCrm(down=True))
    assert book(t, start)["ok"] is False and ActionsLogic(dal).get_bookings(business["id"]) == []
    assert len(ActionsLogic(dal).get_leads(business["id"])) == 1


@pytest.fixture
def hooks(monkeypatch):
    out = []
    monkeypatch.setattr(IntegrationsLogic, "send_webhook", lambda self, b, event, cid, **data: out.append((event, data)))
    return out


def test_only_bookings_go_to_the_crm(dal, business, notifier, hooks):  # noqa: F811
    for event in ("lead", "handoff", "booking"):
        IntegrationsLogic(dal).emit(business, event, None, notifier, name="Dana")
    assert [event for event, _ in hooks] == ["booking"]
    assert [event for event, _ in notifier.sent] == ["lead", "handoff", "booking"]


def booked(dal, business, conversation_id, start):  # noqa: F811
    return ActionsLogic(dal).book(business["id"], conversation_id, "Dana", "0501234567", "Haircut", start, start + H)[0]


def cancel(dal, business, booking_id):
    return set_booking_status(booking_id, BookingStatusModel(status="cancelled"), business["id"], dal)


def whatsapp_chat(dal, business, account, text):  # noqa: F811
    connect(dal, business, account)
    conversation = ChatLogic(dal).create_conversation(business["id"], "whatsapp", USER, "Dana")
    ChatLogic(dal).add_message(conversation["id"], "user", text)
    return conversation["id"]


def test_the_customer_is_told_once_in_whatsapp(dal, business, account, sent, hooks, start):  # noqa: F811
    conversation_id = whatsapp_chat(dal, business, account, "אפשר תור?")
    booking_id = booked(dal, business, conversation_id, start)
    assert cancel(dal, business, booking_id)["customer"] == "sent"
    assert cancel(dal, business, booking_id)["customer"] is None
    assert len(sent) == 1 and sent[0][2].startswith("שלום Dana") and f"{start:%d.%m.%Y %H:%M}" in sent[0][2]
    assert ChatLogic(dal).get_messages(conversation_id)[-1]["content"] == sent[0][2]
    assert [event for event, _ in hooks] == ["booking_cancelled"]


def test_after_24_hours_the_owner_must_call(dal, business, account, sent, hooks, start):  # noqa: F811
    conversation_id = whatsapp_chat(dal, business, account, "Hi")
    dal.execute("UPDATE messages SET created_at = created_at - INTERVAL 25 HOUR WHERE conversation_id = %s", (conversation_id,))
    assert cancel(dal, business, booked(dal, business, conversation_id, start))["customer"] == "none"
    assert sent == [] and len(ChatLogic(dal).get_messages(conversation_id)) == 1


def test_on_the_site_the_message_is_left_in_the_chat(dal, business, chat, sent, hooks, start):  # noqa: F811
    ChatLogic(dal).add_message(chat, "user", "Здравствуйте")
    assert cancel(dal, business, booked(dal, business, chat, start))["customer"] == "chat"
    assert ChatLogic(dal).get_messages(chat)[-1]["content"].startswith("Здравствуйте, Dana")


def test_a_past_booking_is_cancelled_quietly(dal, business, chat, sent, hooks, start):  # noqa: F811
    booking_id = booked(dal, business, chat, start - timedelta(days=30))
    assert cancel(dal, business, booking_id)["customer"] is None and ChatLogic(dal).get_messages(chat) == []


def test_a_cancelled_booking_is_not_restored(dal, business, chat, sent, hooks, start):  # noqa: F811
    booking_id = booked(dal, business, chat, start)
    cancel(dal, business, booking_id)
    with pytest.raises(HTTPException) as err:
        set_booking_status(booking_id, BookingStatusModel(status="confirmed"), business["id"], dal)
    assert err.value.status_code == 409


def test_another_business_cannot_cancel(dal, business, chat, sent, hooks, start):  # noqa: F811
    booking_id = booked(dal, business, chat, start)
    with pytest.raises(HTTPException):
        cancel(dal, {"id": business["id"] + 999999}, booking_id)
    assert ActionsLogic(dal).get_booking(business["id"], booking_id)["status"] == "confirmed"


def test_the_crm_address_is_saved_encrypted(dal, business):
    logic = IntegrationsLogic(dal)
    logic.save(business["id"], "availability", "https://crm.example.com/busy", "whsec_key")
    assert logic.overview(business["id"])["availability"]["account"] == "https://crm.example.com/busy"
    business = BusinessLogic(dal).get_business(business["id"])
    assert [provider for provider, _ in logic.busy_sources(business)] == ["availability"]
    assert channel_service.CANCELLED.keys() == {"en", "he", "ru"}
