"""WhatsApp and Instagram: Meta's webhook, the bot's answer, the owner's answer. Nothing is sent to Meta or Gemini."""
import hashlib
import hmac
import json
import urllib.parse
import uuid
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app import app
from logic.channel_logic import ChannelLogic, ChannelTakenError
from logic.chat_logic import ChatLogic
from routes.integrations_routes import WhatsAppSignupModel, connect_whatsapp, instagram_callback, start_instagram
from services import channel_service, meta_service as meta
from services.channel_service import ChannelService, ChannelWindowError
from services.notification_service import NotificationService
from utils.app_config import AppConfig

USER = "972501234567"


@pytest.fixture
def account():
    return str(uuid.uuid4().int)[:18]


@pytest.fixture
def sent(monkeypatch):
    """What would go to Meta: [(channel, user, text)], or (..., [buttons]) when there are any"""
    out = []

    def send_text(channel, account, token, user, text, options=None, list_label="Choose"):
        out.append((channel, user, text, *([options] if options else [])))
        return f"out-{uuid.uuid4().hex}"
    monkeypatch.setattr(meta, "send_text", send_text)
    monkeypatch.setattr(meta, "instagram_name", lambda user, token: "dana_l")
    return out


@pytest.fixture
def bot(monkeypatch):
    """The bot without Gemini: records the history and the note it got."""
    calls = []

    def answer(self, business, conversation_id, history, note=None, timezone=None):
        calls.append({"text": history[-1]["content"], "note": note, "history": len(history)})
        return "**Haircut** costs 80", [{"type": "choices", "question": "", "options": [{"label": "Today"}, {"label": "Tomorrow"}]}]
    monkeypatch.setattr("services.assistant_service.AssistantService.__init__", lambda self, dal: None)
    monkeypatch.setattr("services.assistant_service.AssistantService.answer", answer)
    return calls


def message(account, text="Hi", channel="whatsapp", user=USER, media=None, name="Dana"):
    return {"kind": "message", "channel": channel, "account": account, "user": user, "id": uuid.uuid4().hex,
            "text": text, "media": media, "name": name if channel == "whatsapp" else None}


def connect(dal, business, account, channel="whatsapp"):
    ChannelLogic(dal).save(business["id"], channel, account, "+1 555", "secret-token")


def whatsapp_payload(account, text="Hi", message_id="wamid.1"):
    return {"object": "whatsapp_business_account", "entry": [{"id": "1", "changes": [{"field": "messages", "value": {
        "metadata": {"phone_number_id": account}, "contacts": [{"wa_id": USER, "profile": {"name": "Dana"}}],
        "messages": [{"from": USER, "id": message_id, "timestamp": "1", "type": "text", "text": {"body": text}}]}}]}]}


def test_the_bot_answers_in_whatsapp(dal, business, account, sent, bot, notifier):
    connect(dal, business, account)
    ChannelService(dal).answer([message(account, "Hi"), message(account, "How much is a haircut?")])
    assert bot[0]["text"] == "Hi\nHow much is a haircut?" and f"+{USER}" in bot[0]["note"]
    assert sent == [("whatsapp", USER, "*Haircut* costs 80", ["Today", "Tomorrow"])]
    row = ChatLogic(dal).get_conversations(business["id"])[0]
    assert (row["channel"], row["customer_name"], row["customer_phone"]) == ("whatsapp", "Dana", f"+{USER}")


def test_the_chat_goes_on_and_a_new_one_starts_after_a_day(dal, business, account, sent, bot, notifier):
    connect(dal, business, account)
    service = ChannelService(dal)
    service.answer([message(account)])
    service.answer([message(account)])
    assert bot[1]["history"] == 3 and ChatLogic(dal).count_conversations(business["id"]) == 1
    dal.execute("UPDATE messages m JOIN conversations c ON c.id = m.conversation_id "
                "SET m.created_at = m.created_at - INTERVAL 25 HOUR WHERE c.business_id = %s", (business["id"],))
    service.answer([message(account)])
    assert bot[2]["history"] == 1 and ChatLogic(dal).count_conversations(business["id"]) == 2


def test_the_bot_is_silent_while_a_person_answers(dal, business, account, sent, bot, notifier):
    connect(dal, business, account)
    service, chat = ChannelService(dal), ChatLogic(dal)
    service.answer([message(account)])
    conversation = chat.get_conversation(business["id"], chat.get_conversations(business["id"])[0]["id"])
    service.send_owner_message(business["id"], conversation, "Dana, this is Yossi")
    chat.add_owner_message(conversation["id"], "Dana, this is Yossi")
    service.answer([message(account, "Great")])
    assert len(bot) == 1 and [s[2] for s in sent][1:] == ["Dana, this is Yossi"]


def test_the_owner_cannot_write_after_24_hours(dal, business, account, sent, bot, notifier):
    connect(dal, business, account)
    service, chat = ChannelService(dal), ChatLogic(dal)
    service.answer([message(account)])
    dal.execute("UPDATE messages m JOIN conversations c ON c.id = m.conversation_id "
                "SET m.created_at = m.created_at - INTERVAL 25 HOUR WHERE c.business_id = %s", (business["id"],))
    conversation = chat.get_conversation(business["id"], chat.get_conversations(business["id"])[0]["id"])
    with pytest.raises(ChannelWindowError):
        service.send_owner_message(business["id"], conversation, "Hello?")
    assert len(sent) == 1


def test_owner_answers_in_the_instagram_app(dal, business, account, sent, bot, notifier):
    connect(dal, business, account, "instagram")
    service, chat = ChannelService(dal), ChatLogic(dal)
    service.answer([message(account, channel="instagram", user="777")])
    row = chat.get_conversations(business["id"])[0]
    assert row["customer_name"] == "dana_l" and row["customer_phone"] is None
    echo = {**message(account, "I am here", "instagram", "777"), "kind": "echo"}
    ChannelLogic(dal).claim(echo["id"])  # an echo of what Nova itself sent changes nothing
    service.owner_wrote_in_app(echo)
    assert chat.get_conversation(business["id"], row["id"])["mode"] == "bot"
    service.owner_wrote_in_app({**echo, "id": uuid.uuid4().hex})
    assert chat.get_conversation(business["id"], row["id"])["mode"] == "human"


def test_a_failed_answer_goes_to_the_team(dal, business, account, sent, bot, notifier, monkeypatch):
    connect(dal, business, account)

    def broken(*args, **kwargs):
        raise RuntimeError("Gemini is down")
    monkeypatch.setattr("services.assistant_service.AssistantService.answer", broken)
    ChannelService(dal).answer([message(account, "Help")])
    row = ChatLogic(dal).get_conversations(business["id"])[0]
    assert row["needs_human"] and row["message_count"] == 2 and len(sent) == 1
    assert sent[0][2] == channel_service.TEXTS["failed"]["en"]
    assert [event for event, _ in notifier.sent] == ["unanswered"]


@pytest.mark.parametrize("language", ["en", "he", "ru"])
def test_the_unanswered_email(business, monkeypatch, language):
    emails = []
    monkeypatch.setattr("services.notification_service.email_configured", lambda: True)
    monkeypatch.setattr("services.notification_service._executor.submit", lambda safe, send, *args: emails.append(args))
    NotificationService().notify({**business, "notify_language": language}, "unanswered", "abc",
                                 app="WhatsApp", message="14:00")
    (_, subject, body, _), = emails
    assert "WhatsApp" in subject and "14:00" in body and "open=abc" in body and "{" not in subject + body


def test_short_texts_follow_the_customers_language():
    assert channel_service.language_of(["כמה עולה תספורת?", "14:00"], "en") == "he"
    assert channel_service.language_of(["שלום", "Сколько стоит?"], "en") == "ru"
    assert channel_service.language_of(["14:00", None], "he") == "he"


def test_a_photo_gets_a_fixed_reply(dal, business, account, sent, bot, notifier):
    connect(dal, business, account)
    ChannelService(dal).answer([message(account, None, media="image")])
    assert not bot and len(sent) == 1
    assert ChatLogic(dal).get_conversations(business["id"])[0]["message_count"] == 2


def test_the_monthly_limit_is_told_once(dal, business, account, sent, bot, notifier):
    connect(dal, business, account)
    dal.execute("UPDATE businesses SET monthly_chat_limit = 1 WHERE id = %s", (business["id"],))
    ChatLogic(dal).create_conversation(business["id"])
    service = ChannelService(dal)
    service.answer([message(account)])
    service.answer([message(account)])
    assert len(sent) == 1 and not bot


def test_meta_errors_are_shown_to_the_owner(dal, business, account, sent, bot, notifier, monkeypatch):
    connect(dal, business, account)

    def refuse(*args):
        raise meta.MetaError("Meta: the token expired")
    monkeypatch.setattr(meta, "send_text", refuse)
    with pytest.raises(meta.MetaError):
        ChannelService(dal).answer([message(account)])
    assert ChannelLogic(dal).overview(business["id"])["whatsapp"]["last_error"] == "Meta: the token expired"


def test_one_number_belongs_to_one_business(dal, business, account):
    connect(dal, business, account)
    connect(dal, business, account)  # again: replaces
    with pytest.raises(ChannelTakenError):
        ChannelLogic(dal).save(business["id"] + 1, "whatsapp", account, "+1", "t")
    assert "secret-token" not in ChannelLogic(dal).find("whatsapp", account)["secret"]


def test_webhook_signature_and_repeats(dal, business, account, monkeypatch):
    monkeypatch.setattr(AppConfig, "meta_app_secret", "app-secret")
    monkeypatch.setattr(AppConfig, "meta_verify_token", "verify-me")
    queued = []
    monkeypatch.setattr(channel_service._executor, "submit", lambda work, key: queued.append(key))
    connect(dal, business, account)
    client = TestClient(app)  # without `with`: the daily job does not start
    url = "/api/channels/meta/webhook"
    ask = {"hub.mode": "subscribe", "hub.challenge": "123"}
    assert client.get(url, params={**ask, "hub.verify_token": "verify-me"}).text == "123"
    assert client.get(url, params={**ask, "hub.verify_token": "wrong"}).status_code == 403

    body = json.dumps(whatsapp_payload(account, message_id=uuid.uuid4().hex)).encode()
    signature = "sha256=" + hmac.new(b"app-secret", body, hashlib.sha256).hexdigest()
    assert client.post(url, content=body, headers={"X-Hub-Signature-256": "sha256=00"}).status_code == 403
    assert client.post(url, content=body).status_code == 403
    key = ("whatsapp", account, USER)
    try:
        for _ in range(2):  # Meta sends the same message twice
            assert client.post(url, content=body, headers={"X-Hub-Signature-256": signature}).status_code == 200
        assert queued == [key] and len(channel_service._pending[key]) == 1
    finally:
        channel_service._pending.pop(key, None)


def test_no_secret_means_nothing_is_accepted(monkeypatch):
    monkeypatch.setattr(AppConfig, "meta_app_secret", None)
    assert not meta.valid_signature(b"{}", "sha256=" + hmac.new(b"", b"{}", hashlib.sha256).hexdigest())


@pytest.fixture
def instagram_login(monkeypatch):
    """Meta's side of Unified Login: `accounts` are the ones the owner chose."""
    for name in ("meta_app_id", "meta_app_secret", "meta_verify_token", "meta_instagram_config_id"):
        monkeypatch.setattr(AppConfig, name, f"x-{name}")
    accounts, calls = [{"id": str(uuid.uuid4().int)[:17], "username": "bella"}], []

    def request(url, token=None, body=None, form=None):
        calls.append((url, token, form))
        if "oauth/access_token" in url:
            return {"access_token": "owner-token"}
        return {"data": accounts} if "assigned_instagram_accounts" in url else {"success": True}
    monkeypatch.setattr(meta, "_request", request)
    return accounts, calls


def test_the_owner_connects_instagram(dal, business, instagram_login):
    accounts, calls = instagram_login
    url = start_instagram(business["id"])["url"]
    query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
    assert url.startswith("https://www.facebook.com/dialog/oauth?") and query["config_id"] == "x-meta_instagram_config_id"
    assert query["response_type"] == "code" and query["override_default_response_type"] == "true"
    answer = instagram_callback(state=query["state"], code="code", error="", dal=dal)
    assert "instagram=connected" in answer.headers["location"]
    account = accounts[0]["id"]
    assert calls[-1] == (f"https://graph.facebook.com/v27.0/{account}/subscribed_apps", "owner-token", {"subscribed_fields": "messages"})
    assert ChannelLogic(dal).find("instagram", account)["business_id"] == business["id"]
    assert ChannelLogic(dal).overview(business["id"])["instagram"]["expires_at"] is None


@pytest.mark.parametrize("chosen", [[], [{"id": "1", "username": "a"}, {"id": "2", "username": "b"}]])
def test_exactly_one_instagram_account(dal, business, instagram_login, chosen):
    instagram_login[0][:] = chosen
    state = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(start_instagram(business["id"])["url"]).query))["state"]
    answer = instagram_callback(state=state, code="code", error="", dal=dal)
    assert "instagram=error" in answer.headers["location"]
    assert not ChannelLogic(dal).overview(business["id"])["instagram"]["connected"]


def test_instagram_payload():
    def event(sender, recipient, **m):
        return {"sender": {"id": sender}, "recipient": {"id": recipient}, "message": {"mid": "m", **m}}
    items = meta.parse_webhook({"object": "instagram", "entry": [{"id": "1", "messaging": [
        event("cust", "biz", text="Hi"), event("biz", "cust", text="Yes", is_echo=True),
        event("cust", "biz", attachments=[{"type": "image"}]), event("cust", "biz", is_deleted=True),
        {"sender": {"id": "cust"}, "recipient": {"id": "biz"}, "read": {"mid": "m"}}]}]})
    assert [(i["kind"], i["account"], i["user"], i["text"], i["media"]) for i in items] == [
        ("message", "biz", "cust", "Hi", None), ("echo", "biz", "cust", "Yes", None),
        ("message", "biz", "cust", None, "image")]


def test_buttons_as_each_app_takes_them(monkeypatch):
    bodies = []
    monkeypatch.setattr(meta, "_request", lambda url, token=None, body=None, form=None: bodies.append(body) or {})
    meta.send_text("whatsapp", "1", "t", USER, "When?", ["Today", "Tomorrow"])
    meta.send_text("whatsapp", "1", "t", USER, "When?", ["Sun", "Mon", "Tue", "Wed"], "Choose")
    meta.send_text("instagram", "1", "t", "777", "When?", ["Today", "Tomorrow"])
    buttons, rows, instagram = bodies
    assert [b["reply"]["title"] for b in buttons["interactive"]["action"]["buttons"]] == ["Today", "Tomorrow"]
    assert rows["interactive"]["type"] == "list" and len(rows["interactive"]["action"]["sections"][0]["rows"]) == 4
    assert [q["title"] for q in instagram["message"]["quick_replies"]] == ["Today", "Tomorrow"]


@pytest.fixture
def signup(monkeypatch):
    """Meta's side of Embedded Signup: records the requests. The owner's account has one number, "555"."""
    for name in ("meta_app_id", "meta_app_secret", "meta_verify_token", "meta_signup_config_id"):
        monkeypatch.setattr(AppConfig, name, "x")
    calls = []

    def request(url, token=None, body=None, form=None):
        calls.append((url.split("/v25.0/")[1].split("?")[0], token, body))
        if "oauth/access_token" in url:
            return {"access_token": "owner-token"}
        return {"data": [{"id": signup_number, "display_phone_number": "+972 50-123"}]} if "/phone_numbers" in url else {}
    signup_number = str(uuid.uuid4().int)[:15]
    monkeypatch.setattr(AppConfig, "meta_api_version", "v25.0")
    monkeypatch.setattr(meta, "_request", request)
    calls.append(signup_number)
    return calls


def signup_body(**values):
    return WhatsAppSignupModel(code="code-from-meta", account_id="99999", **values)


def test_the_owner_connects_their_own_number(dal, business, signup):
    number = signup.pop(0)
    assert connect_whatsapp(signup_body(phone_number_id=number), business["id"], dal) == {"account": "+972 50-123"}
    assert [c[0] for c in signup] == ["oauth/access_token", "99999/phone_numbers", f"{number}/register", "99999/subscribed_apps"]
    assert all(c[1] == "owner-token" for c in signup[1:]) and len(signup[2][2]["pin"]) == 6
    assert ChannelLogic(dal).find("whatsapp", number)["business_id"] == business["id"]


def test_a_number_of_the_phone_app_is_not_registered_again(dal, business, signup):
    number = signup.pop(0)
    connect_whatsapp(signup_body(in_phone_app=True), business["id"], dal)
    assert not any("register" in c[0] for c in signup) and ChannelLogic(dal).find("whatsapp", number)


def test_a_number_of_someone_else_is_refused(dal, business, signup):
    signup.pop(0)
    with pytest.raises(HTTPException) as err:
        connect_whatsapp(signup_body(phone_number_id="1234567"), business["id"], dal)
    assert err.value.status_code == 400 and not ChannelLogic(dal).overview(business["id"])["whatsapp"]["connected"]


def test_an_answer_from_the_whatsapp_business_app(account):
    items = meta.parse_webhook({"object": "whatsapp_business_account", "entry": [{"id": "1", "changes": [{
        "field": "smb_message_echoes", "value": {"metadata": {"phone_number_id": account}, "message_echoes": [
            {"from": "1", "to": USER, "id": "m1", "type": "text", "text": {"body": "I am here"}}]}}]}]})
    assert [(i["kind"], i["account"], i["user"], i["text"]) for i in items] == [("echo", account, USER, "I am here")]


def test_long_answers_stay_text():
    cards = [{"type": "choices", "question": "", "options": [{"label": "A very long answer that does not fit"}, {"label": "No"}]}]
    assert meta.tap_options(cards, "whatsapp") == [] and meta.tap_options(cards, "instagram") == []
    assert meta.cards_text(cards) == "• A very long answer that does not fit\n• No"


def test_a_tap_comes_back_as_text(account):
    payload = whatsapp_payload(account)
    payload["entry"][0]["changes"][0]["value"]["messages"] = [{
        "from": USER, "id": "m", "type": "interactive",
        "interactive": {"type": "button_reply", "button_reply": {"id": "choice-0", "title": "Today"}}}]
    assert [(i["kind"], i["text"], i["media"]) for i in meta.parse_webhook(payload)] == [("message", "Today", None)]


def test_long_hebrew_is_split_for_instagram():
    text = "שלום וברוכים הבאים. " * 100
    parts = meta.split_text(text, "instagram")
    assert all(len(p.encode()) <= 1000 for p in parts) and len(parts) > 1
    assert "".join(parts).replace(" ", "") == text.replace(" ", "")


def test_markdown_becomes_plain_text():
    text = "# Prices\n- **Cut**: 80\n- [Site](https://a.co/x)"
    assert meta.plain_text(text, "whatsapp") == "*Prices*\n• *Cut*: 80\n• Site: https://a.co/x"
    assert meta.plain_text(text, "instagram") == "Prices\n• Cut: 80\n• Site: https://a.co/x"
