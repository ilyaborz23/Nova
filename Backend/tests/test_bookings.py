import threading
import time
from datetime import datetime, timedelta
import pytest
from logic.actions_logic import ActionsLogic, SlotTakenError
from logic.business_logic import BusinessLogic
from logic.chat_logic import ChatLogic
from services.assistant_service import AssistantService, _valid_name
from services.notification_service import NotificationService
from services.google_calendar_service import CalendarError
from utils.dal import DAL

H = timedelta(hours=1)


def next_weekday(weekday, hour=10):
    """The next date (at least 2 days ahead) that falls on `weekday` (Mon=0), at `hour`:00."""
    day = datetime.now() + timedelta(days=2)
    while day.weekday() != weekday:
        day += timedelta(days=1)
    return day.replace(hour=hour, minute=0, second=0, microsecond=0)


@pytest.fixture
def start():
    return next_weekday(0)  # a Monday, 10:00


def book(dal, business, conversation, start, end, busy=None):
    try:
        return ActionsLogic(dal).book(business["id"], conversation, "Dana", "0501234567", "Haircut",
                                      start, end, busy_elsewhere=busy)
    except SlotTakenError:
        return "taken"


def test_overlapping_bookings_are_refused(dal, business, chat, start):
    other = ChatLogic(dal).create_conversation(business["id"])["id"]
    assert book(dal, business, chat, start, start + H)[1] is True
    assert book(dal, business, other, start + H / 2, start + H * 1.5) == "taken"
    assert book(dal, business, other, start - H / 2, start + H / 2) == "taken"
    assert book(dal, business, other, start + H, start + 2 * H)[1] is True  # right after: fine


def test_cancelled_booking_frees_the_time(dal, business, chat, start):
    booking_id, _ = book(dal, business, chat, start, start + H)
    ActionsLogic(dal).set_booking_status(business["id"], booking_id, "cancelled")
    other = ChatLogic(dal).create_conversation(business["id"])["id"]
    assert book(dal, business, other, start, start + H)[1] is True


def test_same_chat_repeating_the_call_keeps_one_booking(dal, business, chat, start):
    first = book(dal, business, chat, start, start + H)
    again = book(dal, business, chat, start, start + H)
    assert again == (first[0], False)


def test_busy_calendar_refuses(dal, business, chat, start):
    assert book(dal, business, chat, start, start + H, busy=lambda: True) == "taken"


def test_two_chats_at_the_same_moment_get_one_booking(dal, business, start):
    chats = [ChatLogic(dal).create_conversation(business["id"])["id"] for _ in range(2)]
    results = []

    def attempt(conversation):
        own = DAL()
        try:  # a slow calendar check widens the race window
            results.append(book(own, business, conversation, start, start + H, busy=lambda: time.sleep(0.5)))
        finally:
            own.close()

    threads = [threading.Thread(target=attempt, args=(c,)) for c in chats]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(r == "taken" for r in results) == [False, True]


# ---------- the bot's tools ----------

class DownCalendar:
    def busy(self, start, end):
        raise CalendarError("Google is down")


def tools(dal, business, chat, notifier, monkeypatch, calendar=None, crm=None):
    monkeypatch.setattr("logic.integrations_logic.IntegrationsLogic.calendar", lambda self, b: calendar)
    monkeypatch.setattr("logic.integrations_logic.IntegrationsLogic.crm_slots", lambda self, b: crm)
    monkeypatch.setattr("logic.integrations_logic.IntegrationsLogic.calendar_failed", lambda self, *a: None)
    business = BusinessLogic(dal).get_business(business["id"])
    service = AssistantService(dal, llm=object(), notifier=notifier)
    return {name: fn for name, (_, fn) in service._tools(business, chat, datetime.now()).items()}


def test_calendar_down_books_nothing_and_saves_a_lead(dal, business, chat, notifier, monkeypatch, start):
    t = tools(dal, business, chat, notifier, monkeypatch, calendar=DownCalendar())
    result = t["book_appointment"](name="Dana", phone="0501234567", service="Haircut",
                                   date_time=start.isoformat(timespec="minutes"))
    assert result["ok"] is False
    assert ActionsLogic(dal).get_bookings(business["id"]) == []
    leads = ActionsLogic(dal).get_leads(business["id"])
    assert len(leads) == 1 and "Haircut" in leads[0]["note"]
    assert [event for event, _ in notifier.sent] == ["lead"]


@pytest.mark.parametrize("name", ["", "לקוח", "Customer", "WhatsApp user", "לא ידוע", "клиент", "+972501234567", "-"])
def test_a_made_up_name_books_nothing(dal, business, chat, notifier, monkeypatch, start, name):
    t = tools(dal, business, chat, notifier, monkeypatch)
    result = t["book_appointment"](name=name, phone="0501234567", service="Haircut",
                                   date_time=start.isoformat(timespec="minutes"))
    assert result["ok"] is False and "name" in result["error"]
    assert t["save_lead"](name=name, phone="0501234567")["ok"] is False
    assert ActionsLogic(dal).get_bookings(business["id"]) == [] and notifier.sent == []


@pytest.mark.parametrize("name", ["דנה", "Илья", "Guest, Dana", "Li", "Ben Guest"])
def test_real_names_are_accepted(name):
    assert _valid_name(name)


@pytest.mark.parametrize("language", ["en", "he", "ru"])
def test_the_owners_email_about_a_moved_booking(business, monkeypatch, start, language):
    emails = []
    monkeypatch.setattr("services.notification_service.email_configured", lambda: True)
    monkeypatch.setattr("services.notification_service._executor.submit", lambda safe, send, *args: emails.append(args))
    # The `notifier` fixture is not used here: this is the real text
    NotificationService().notify({**business, "notify_language": language}, "booking", "abc", booking_id=1, name="Dana",
                                 phone="0501234567", service="Haircut", starts_at=start + H, moved_from=start)
    (_, subject, body, _), = emails
    assert "Dana" in body and "0501234567" in body and "Haircut" in subject
    assert f"{start:%H:%M}" in body and f"{start + H:%H:%M}" in body and "{" not in subject + body


def set_hours(dal, business, days):
    BusinessLogic(dal).update_business(business["id"], {"opening_hours": {"enabled": True, "days": days}})


def test_booking_hours_are_enforced(dal, business, chat, notifier, monkeypatch):
    days = {d: ["09:00", "18:00"] for d in ("sun", "mon", "tue", "wed", "thu")}
    days.update(fri=["09:00", "13:00"], sat=None)
    set_hours(dal, business, days)
    t = tools(dal, business, chat, notifier, monkeypatch)

    def try_book(when, minutes=60):
        return t["book_appointment"](name="Dana", phone="0501234567", service="Haircut",
                                     date_time=when.isoformat(timespec="minutes"), duration_minutes=minutes)

    saturday, friday = next_weekday(5, 10), next_weekday(4, 12)
    assert try_book(saturday)["ok"] is False                     # closed all day
    assert try_book(friday, minutes=90)["ok"] is False           # would end 13:30, after closing
    assert try_book(friday.replace(hour=8))["ok"] is False       # before opening
    assert try_book(friday, minutes=60)["ok"] is True            # 12:00-13:00 fits
    assert t["check_availability"](date=saturday.date().isoformat())["open"] is False
    assert t["check_availability"](date=friday.date().isoformat())["booking_hours"] == "09:00-13:00"


def test_a_second_yes_does_not_book_again(dal, business, chat, notifier, monkeypatch, start):
    """A customer who is booked says "yes, book it" again: the model must not take a second time."""
    book_it = tools(dal, business, chat, notifier, monkeypatch)["book_appointment"]
    first = book_it(name="Dana", phone="0501234567", service="Haircut", date_time=start.isoformat(timespec="minutes"))
    assert first["ok"]
    later = (start + H / 2).isoformat(timespec="minutes")
    again = book_it(name="Dana", phone="0501234567", service="Haircut", date_time=later)
    assert again["ok"] is False and again["already_booked"]
    rows = dal.get_table("SELECT status FROM bookings WHERE conversation_id = %s", (chat,))
    assert [r["status"] for r in rows] == ["confirmed"]


def test_moving_a_booking_cancels_the_old_one(dal, business, chat, notifier, monkeypatch, start):
    book_it = tools(dal, business, chat, notifier, monkeypatch)["book_appointment"]
    old = book_it(name="Dana", phone="0501234567", service="Haircut", date_time=start.isoformat(timespec="minutes"))
    # 30 minutes later overlaps the old booking: it is the customer's own, so the move is allowed
    moved = book_it(name="Dana", phone="0501234567", service="Haircut",
                    date_time=(start + H / 2).isoformat(timespec="minutes"), change_existing=True)
    assert moved["ok"] and moved["booking_id"] != old["booking_id"]
    status = {r["id"]: r["status"] for r in dal.get_table("SELECT id, status FROM bookings WHERE conversation_id = %s", (chat,))}
    assert status == {old["booking_id"]: "cancelled", moved["booking_id"]: "confirmed"}
    assert "moved_from" not in notifier.sent[0][1] and notifier.sent[1][1]["moved_from"] == start


def test_another_appointment_is_a_second_booking(dal, business, chat, notifier, monkeypatch, start):
    book_it = tools(dal, business, chat, notifier, monkeypatch)["book_appointment"]
    book_it(name="Dana", phone="0501234567", service="Haircut", date_time=start.isoformat(timespec="minutes"))
    second = book_it(name="Dana", phone="0501234567", service="Coloring",
                     date_time=(start + 2 * H).isoformat(timespec="minutes"), another_appointment=True)
    assert second["ok"]
    assert len(dal.get_table("SELECT id FROM bookings WHERE conversation_id = %s AND status != 'cancelled'", (chat,))) == 2


class WritableCalendar:
    def __init__(self, dal, fail=False):
        self.dal = dal
        self.fail = fail
        self.deleted = []

    def busy(self, start, end):
        assert not self.dal.connection.in_transaction
        return []

    def create_event(self, *args):
        assert not self.dal.connection.in_transaction
        if self.fail:
            raise CalendarError("write failed")
        return "new-event"

    def delete_event(self, event_id):
        self.deleted.append(event_id)


@pytest.mark.parametrize("failure", ["google", "database", None])
def test_move_with_calendar(dal, business, chat, notifier, monkeypatch, start, failure):
    old, _ = book(dal, business, chat, start, start + H)
    cal = WritableCalendar(dal, fail=failure == "google")
    fn = tools(dal, business, chat, notifier, monkeypatch, calendar=cal)["book_appointment"]
    args = dict(name="Dana", phone="0501234567", service="Haircut",
                date_time=(start + H).isoformat(timespec="minutes"), change_existing=True)
    if failure == "database":
        def fail(*args):
            raise RuntimeError("save failed")
        monkeypatch.setattr(ActionsLogic, "set_calendar_event", fail)
        with pytest.raises(RuntimeError, match="save failed"):
            fn(**args)
        assert cal.deleted == ["new-event"]
    elif failure == "google":
        assert fn(**args)["booked"] is False
        assert [event for event, _ in notifier.sent] == ["lead"]
    else:
        assert fn(**args)["ok"]
    rows = ActionsLogic(dal).get_bookings(business["id"])
    active = [r for r in rows if r["status"] != "cancelled"]
    assert len(active) == 1
    if failure:
        assert active[0]["id"] == old and len(rows) == 1
    else:
        assert not ActionsLogic(dal).set_booking_status(business["id"], old, "confirmed")
        assert active[0]["in_calendar"] and active[0]["starts_at"] == start + H


def test_two_moves_of_same_booking(dal, business, chat, start):
    from concurrent.futures import ThreadPoolExecutor
    old, _ = book(dal, business, chat, start, start + H)
    barrier = threading.Barrier(2, timeout=5)

    def move(at):
        own = DAL()
        try:
            ActionsLogic(own).book(business["id"], chat, "Dana", "0501234567", "Haircut", at, at + H,
                                   moving_booking_id=old, busy_elsewhere=lambda: barrier.wait() is None)
            return True
        except SlotTakenError:
            return False
        finally:
            own.close()

    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(move, [start + H, start + 2 * H])) == 1
