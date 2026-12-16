"""Customers' messages from WhatsApp and Instagram: from Meta's webhook to the bot's answer in the same app."""
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from fastapi import HTTPException
from logic.business_logic import BusinessLogic
from logic.channel_logic import ChannelLogic
from logic.chat_logic import ChatLogic
from logic.usage_logic import ChatLimitError, UsageLogic
from services import meta_service as meta
from services.notification_service import NotificationService
from services.reply_service import reply_to_customer
from utils.app_config import AppConfig
from utils.dal import DAL
from utils.rate_limit import RateLimiter, chat_limiter

logger = logging.getLogger("nova.channels")

APP_NAMES = {"whatsapp": "WhatsApp", "instagram": "Instagram"}
GATHER_SECONDS = 2  # people send a thought in several short messages: they get one answer
ECHO_SECONDS = 5  # by then the id of a message Nova sent is saved

TEXTS = {
    # A photo, a voice message...: the bot reads only text
    "media": {
        "en": "I can only read text messages for now. Could you write it in words?",
        "he": "כרגע אני יכול לקרוא רק הודעות טקסט. אפשר לכתוב לי את זה במילים?",
        "ru": "Пока я понимаю только текст. Напишите, пожалуйста, словами.",
    },
    "failed": {
        "en": "Thank you, we got your message. The team will reply here soon.",
        "he": "תודה, קיבלנו את ההודעה. הצוות יענה לכם כאן בהקדם.",
        "ru": "Спасибо, мы получили ваше сообщение. Команда скоро ответит здесь.",
    },
    "limit": {
        "en": "The automatic chat is not available right now. Please contact us by phone.",
        "he": "המענה האוטומטי לא זמין כרגע. אפשר לפנות אלינו בטלפון.",
        "ru": "Автоответчик сейчас недоступен. Свяжитесь с нами, пожалуйста, по телефону.",
    },
}

# The owner cancelled the booking in the dashboard
CANCELLED = {
    "en": "Hello {name}, unfortunately your appointment ({service}, {when}) was cancelled. "
          "Write to me here to choose another time.",
    "he": "שלום {name}, לצערנו התור שלך ({service}, {when}) בוטל. אפשר לכתוב לי כאן ולבחור מועד אחר.",
    "ru": "Здравствуйте, {name}! К сожалению, ваша запись ({service}, {when}) отменена. "
          "Напишите мне здесь, чтобы выбрать другое время.",
}

# WhatsApp's button that opens a list, when there are more than 3 answers
LIST_LABELS = {"en": "Choose", "he": "בחירה", "ru": "Выбрать"}

_limit_told = RateLimiter(1, window=24 * 3600)  # "not available" at most once a day per customer
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="channels")
_echoes = ThreadPoolExecutor(max_workers=2, thread_name_prefix="echoes")
_pending = {}  # (channel, account, user) -> messages not answered yet
_lock = threading.Lock()


def language_of(texts, default):
    """The language of the newest text that has letters ("14:00" has none), else `default`."""
    for text in reversed(texts):
        for letters, language in (("[\u0590-\u05ff]", "he"), ("[\u0400-\u04ff]", "ru"), ("[A-Za-z]", "en")):
            if re.search(letters, text or ""):
                return language
    return default if default in LIST_LABELS else "en"


class ChannelWindowError(Exception):
    """More than 24 hours since the customer's latest message: Meta does not deliver."""


class ChannelService:
    def __init__(self, dal):
        self.dal = dal
        self.channels = ChannelLogic(dal)
        self.chat = ChatLogic(dal)

    def send(self, connection, user, text, options=None, list_label="Choose"):
        """Sends the text (in parts if it is long), with `options` as buttons under the last part. Raises MetaError; the owner sees it on the Integrations page."""
        channel = connection["channel"]
        try:
            token = self.channels.token(connection)
            parts = meta.split_text(text, channel, bool(options))
            for number, part in enumerate(parts, 1):
                buttons = options if number == len(parts) else None
                message_id = meta.send_text(channel, connection["external_id"], token, user, part, buttons, list_label)
                if message_id:
                    self.channels.claim(message_id)  # so its echo is not taken for the owner's own message
        except (meta.MetaError, RuntimeError) as err:
            self.channels.record_result(connection["id"], err)
            raise meta.MetaError(str(err)) from None
        self.channels.record_result(connection["id"])

    def send_owner_message(self, business_id, conversation, text):
        """The owner's answer from the dashboard goes to the customer's WhatsApp / Instagram."""
        channel, user = conversation["channel"], conversation["channel_user"]
        connection = self.channels.of_business(business_id, channel)
        if not connection:
            raise meta.MetaError(f"{APP_NAMES[channel]} is not connected, so the message was not sent.")
        if not self.channels.can_write(business_id, channel, user):
            raise ChannelWindowError()
        self.send(connection, user, text)

    def tell_cancelled(self, business, booking):
        """Writes to the customer, in the chat they booked in, that the owner cancelled. Returns "sent" (WhatsApp /
        Instagram), "chat" (left in the site's chat: seen only if they open it again) or "none" (not possible)."""
        conversation = booking["conversation_id"] and self.chat.get_conversation(business["id"], booking["conversation_id"])
        if not conversation:
            return "none"
        written = [m["content"] for m in self.chat.get_messages(conversation["id"]) if m["role"] == "user"]
        text = CANCELLED[language_of(written, business["widget_language"])].format(
            name=booking["name"], service=booking["service"], when=booking["starts_at"].strftime("%d.%m.%Y %H:%M"))
        if conversation["channel"] != "site":
            try:
                self.send_owner_message(business["id"], conversation, text)
            except (ChannelWindowError, meta.MetaError) as err:
                logger.warning("A cancellation did not reach the customer (business %s): %s", business["id"],
                               err or "more than 24 hours passed")
                return "none"
        self.chat.add_message(conversation["id"], "assistant", text)
        return "sent" if conversation["channel"] != "site" else "chat"

    def _conversation(self, business, connection, user, name):
        """The customer's chat, a new one if needed. None when the month's chats are used up."""
        channel = connection["channel"]
        conversation_id = self.channels.current_conversation(business["id"], channel, user)
        if conversation_id:
            return self.chat.get_conversation(business["id"], conversation_id)
        limit = UsageLogic.limit(business)
        try:
            if UsageLogic(self.dal).check_new_chat(business):
                NotificationService().notify(business, "limit_warning", None, limit=limit)
        except ChatLimitError as err:
            if err.first_time:
                NotificationService().notify(business, "limit", None, limit=limit)
            return None
        if channel == "instagram" and not name:
            name = meta.instagram_name(user, self.channels.token(connection))
        return self.chat.create_conversation(business["id"], channel, user, name)

    def answer(self, items):
        """Answers one customer's new messages together."""
        first = items[0]
        channel, user = first["channel"], first["user"]
        connection = self.channels.find(channel, first["account"])
        business = connection and BusinessLogic(self.dal).get_business(connection["business_id"])
        if not business or not business["is_active"]:
            return
        conversation = self._conversation(business, connection, user, first["name"])
        # Nova's own short texts: in the language the customer writes in
        before = self.chat.get_history(conversation["id"]) if conversation else []
        language = language_of([m["content"] for m in before if m["role"] == "user"] + [i["text"] for i in items],
                               business["widget_language"])
        if not conversation:
            try:
                _limit_told.check((channel, first["account"], user))
            except HTTPException:
                return
            self.send(connection, user, TEXTS["limit"][language])
            return

        content = "\n".join(i["text"] or f"[{i['media']}]" for i in items)[:4000]
        if not any(i["text"] for i in items) and conversation["mode"] == "bot":
            self.chat.add_message(conversation["id"], "user", content)
            reply = TEXTS["media"][language]
            self.chat.add_message(conversation["id"], "assistant", reply)
            self.send(connection, user, reply)
            return

        try:
            result = reply_to_customer(self.dal, business, conversation, content,
                                       channel_note=self._note(channel, user))
        except Exception:
            # Nobody is there to press "try again": the team gets the message instead
            logger.exception("The assistant could not answer on %s (business %s)", channel, business["id"])
            self.chat.add_message(conversation["id"], "user", content)
            self.chat.set_title_if_new(conversation["id"], content)
            self.chat.mark_waiting(conversation["id"])
            NotificationService().notify(business, "unanswered", conversation["id"],
                                         app=APP_NAMES[channel], message=content)
            reply = TEXTS["failed"][language]
            self.chat.add_message(conversation["id"], "assistant", reply)
            self.send(connection, user, reply)
            return
        message = result["assistant_message"]
        if message:
            options = meta.tap_options(message["cards"], channel)
            text = "\n\n".join(x for x in (meta.plain_text(message["content"], channel),
                                           meta.cards_text(message["cards"], with_options=not options)) if x)
            self.send(connection, user, text, options, LIST_LABELS[language])

    @staticmethod
    def _note(channel, user):
        note = (f"The customer writes in {APP_NAMES[channel]}. Keep answers under 500 characters, without tables "
                "or headings. Offer at most 3 answer buttons, each up to 20 characters long.")
        if channel == "whatsapp" and user.isdigit():
            note += (f" Their WhatsApp number is +{user}: when a phone number is needed, ask whether to use this one "
                     "instead of asking them to type it.")
        return note

    def owner_wrote_in_app(self, item):
        """The owner answered in the Instagram or WhatsApp Business app itself: it is their chat now, the bot stays silent."""
        if not self.channels.claim(item["id"]):
            return  # Nova sent it
        connection = self.channels.find(item["channel"], item["account"])
        if not connection:
            return
        conversation_id = self.channels.current_conversation(connection["business_id"], item["channel"], item["user"])
        if conversation_id:
            self.chat.add_owner_message(conversation_id, item["text"] or f"[{item['media']}]")


# ---------- the queue ----------

def _with_service(action, *args):
    """Runs action(service, *args) with a database connection of its own. Never raises."""
    dal = None
    try:
        dal = DAL()
        action(ChannelService(dal), *args)
    except meta.MetaError as err:
        logger.error("Not sent: %s", err)
    except Exception:
        logger.exception("Could not handle a channel message")
    finally:
        if dal:
            dal.close()


def _work(key):
    """Answers one customer's messages in order, until there are no new ones."""
    while True:
        time.sleep(GATHER_SECONDS)
        with _lock:
            items = _pending[key]
            if not items:
                del _pending[key]
                return
            _pending[key] = []
        _with_service(ChannelService.answer, items)


def _echo(item):
    time.sleep(ECHO_SECONDS)
    _with_service(ChannelService.owner_wrote_in_app, item)


def receive(dal, payload):
    """Queues what Meta sent and returns at once: Meta wants a quick answer, the bot needs seconds."""
    channels = ChannelLogic(dal)
    for item in meta.parse_webhook(payload):
        connection = channels.find(item["channel"], item["account"])
        if not connection:
            logger.warning("A %s message for an account that is not connected: %s", item["channel"], item["account"])
            continue
        if item["kind"] == "failed":
            channels.record_result(connection["id"], item["text"])
            logger.error("WhatsApp did not deliver a message of business %s: %s",
                         connection["business_id"], item["text"])
            continue
        if item["kind"] == "echo":
            _echoes.submit(_echo, item)
            continue
        if not channels.claim(item["id"]):
            continue
        key = (item["channel"], item["account"], item["user"])
        try:
            chat_limiter.check(key)
        except HTTPException:
            logger.warning("Too many messages from one customer of business %s", connection["business_id"])
            continue
        with _lock:
            if key in _pending:
                _pending[key].append(item)
                continue
            _pending[key] = [item]
        _executor.submit(_work, key)


def daily_upkeep(dal):
    """Once a day: Instagram tokens live 60 days and are renewed in time; old message ids are deleted."""
    channels = ChannelLogic(dal)
    channels.forget_old_ids()
    if not AppConfig.instagram_app_secret:
        return
    for connection in channels.expiring():
        try:
            channels.set_token(connection["id"], *meta.instagram_refresh(channels.token(connection)))
        except (meta.MetaError, RuntimeError) as err:
            logger.error("Instagram token of business %s was not renewed: %s", connection["business_id"], err)
            channels.record_result(connection["id"], err)
