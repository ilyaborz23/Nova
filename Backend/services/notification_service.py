import html
import json
import logging
import re
import smtplib
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from email.message import EmailMessage
from email.utils import formataddr
from fastapi import HTTPException
from utils.app_config import AppConfig
from utils.rate_limit import RateLimiter

logger = logging.getLogger("nova.notify")

# Sending takes a few seconds (SMTP, Meta API): it runs here, after the customer already got the answer.
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="notify")
_hourly = RateLimiter(AppConfig.notify_hourly_limit, window=3600, scope="notification_service._hourly")

# Which business setting turns each event on, and its WhatsApp template (approved in Meta, see docs/WHATSAPP.md)
EVENTS = {
    "lead": {"setting": "notify_leads", "template": "nova_new_lead"},
    "booking": {"setting": "notify_bookings", "template": "nova_new_booking"},
    "handoff": {"setting": "notify_handoff", "template": "nova_human_needed"},
    # The bot itself failed in WhatsApp / Instagram (Gemini is down): email only
    "unanswered": {"setting": "notify_handoff", "template": None},
    # The monthly chat limit was reached: always on, email only (there is no WhatsApp template for it)
    "limit": {"setting": None, "template": None},
    "limit_warning": {"setting": None, "template": None},
}

# Email texts. {link} opens the conversation in the dashboard.
TEXTS = {
    "en": {
        "lead_subject": "New lead: {name}, {phone}",
        "lead_body": "New lead from the {business} chat.\n\nName: {name}\nPhone: {phone}\nRequest: {note}\n\n"
                     "Call them back soon. The conversation: {link}",
        "booking_subject": "New booking: {service}, {when}",
        "booking_body": "A customer booked in the {business} chat.\n\nService: {service}\nWhen: {when}\n"
                        "Name: {name}\nPhone: {phone}\nNote: {note}\n\n"
                        "The booking is confirmed, you don't need to do anything. The conversation: {link}",
        "booking_moved": "The customer moved it from {moved_from}: that time is free again.",
        "handoff_subject": "A customer is waiting for you in the chat",
        "handoff_body": "A customer in the {business} chat asked to talk to a person.\nReason: {reason}\n\n"
                        "Reply within {minutes} minutes, or the bot answers them again: {link}",
        "unanswered_subject": "A customer in {app} did not get an answer",
        "unanswered_body": "The assistant could not answer a customer of {business} in {app} because of a temporary "
                           "failure. The customer was told that the team will reply soon.\n\nMessage: {message}\n\n"
                           "Answer them here: {link}\n\nIf they write again, the assistant will try to answer.",
        "limit_warning_subject": "80% of this month's {limit} chat conversations are used",
        "limit_warning_body": "The {business} chat has used 80% of its {limit} new conversations for this month.\n\n"
                              "When all are used, new customers cannot start a chat until the 1st of next month. "
                              "To raise the limit, contact Nova.\n\nYour conversations: {dashboard}",
        "limit_subject": "Your chat reached its {limit} conversations for this month",
        "limit_body": "The {business} chat reached its limit of {limit} new conversations this month.\n\n"
                      "New customers cannot start a chat until the 1st of next month; chats already started "
                      "continue. To raise the limit, contact Nova.\n\nYour conversations: {dashboard}",
        "test_subject": "Nova: test notification",
        "test_body": "It works! Notifications from the {business} chat will arrive here.",
        "none": "-",
    },
    "he": {
        "lead_subject": "ליד חדש: {name}, {phone}",
        "lead_body": "ליד חדש מהצ'אט של {business}.\n\nשם: {name}\nטלפון: {phone}\nבקשה: {note}\n\n"
                     "כדאי לחזור אליו בהקדם. השיחה: {link}",
        "booking_subject": "תור חדש: {service}, {when}",
        "booking_body": "נקבע תור בצ'אט של {business}.\n\nשירות: {service}\nמתי: {when}\n"
                        "שם: {name}\nטלפון: {phone}\nהערה: {note}\n\n"
                        "התור מאושר, אין צורך לעשות כלום. השיחה: {link}",
        "booking_moved": "הלקוח העביר את התור מ-{moved_from}: השעה הקודמת התפנתה.",
        "handoff_subject": "לקוח מחכה לכם בצ'אט",
        "handoff_body": "לקוח בצ'אט של {business} ביקש לדבר עם נציג.\nסיבה: {reason}\n\n"
                        "ענו תוך {minutes} דקות, אחרת הבוט יחזור לענות לו: {link}",
        "unanswered_subject": "לקוח ב-{app} לא קיבל תשובה",
        "unanswered_body": "העוזר לא הצליח לענות ללקוח של {business} ב-{app} בגלל תקלה זמנית. "
                           "הלקוח קיבל הודעה שהצוות יענה בהקדם.\n\nההודעה: {message}\n\n"
                           "ענו לו כאן: {link}\n\nאם הלקוח יכתוב שוב, העוזר ינסה לענות.",
        "limit_warning_subject": "נוצלו 80% מ-{limit} השיחות של החודש",
        "limit_warning_body": "הצ'אט של {business} ניצל 80% מ-{limit} השיחות החדשות של החודש.\n\n"
                              "כשכולן ינוצלו, לקוחות חדשים לא יוכלו לפתוח שיחה עד ה-1 בחודש הבא. "
                              "כדי להגדיל את המגבלה, פנו ל-Nova.\n\nהשיחות שלכם: {dashboard}",
        "limit_subject": "הצ'אט שלכם הגיע ל-{limit} שיחות החודש",
        "limit_body": "הצ'אט של {business} הגיע למגבלה של {limit} שיחות חדשות החודש.\n\n"
                      "לקוחות חדשים לא יוכלו לפתוח שיחה עד ה-1 בחודש הבא; שיחות שכבר התחילו ממשיכות. "
                      "כדי להגדיל את המגבלה, פנו ל-Nova.\n\nהשיחות שלכם: {dashboard}",
        "test_subject": "Nova: הודעת בדיקה",
        "test_body": "זה עובד! ההתראות מהצ'אט של {business} יגיעו לכאן.",
        "none": "-",
    },
    "ru": {
        "lead_subject": "Новый лид: {name}, {phone}",
        "lead_body": "Новый лид из чата {business}.\n\nИмя: {name}\nТелефон: {phone}\nЗапрос: {note}\n\n"
                     "Перезвоните поскорее. Переписка: {link}",
        "booking_subject": "Новая запись: {service}, {when}",
        "booking_body": "Клиент записался в чате {business}.\n\nУслуга: {service}\nКогда: {when}\n"
                        "Имя: {name}\nТелефон: {phone}\nКомментарий: {note}\n\n"
                        "Запись подтверждена, делать ничего не нужно. Переписка: {link}",
        "booking_moved": "Клиент перенёс запись с {moved_from}: прежнее время снова свободно.",
        "handoff_subject": "Клиент ждёт вас в чате",
        "handoff_body": "Клиент в чате {business} просит живого человека.\nПричина: {reason}\n\n"
                        "Ответьте в течение {minutes} мин., иначе бот снова начнёт отвечать сам: {link}",
        "unanswered_subject": "Клиент в {app} не получил ответ",
        "unanswered_body": "Из-за временного сбоя ассистент не смог ответить клиенту {business} в {app}. "
                           "Клиенту написали, что команда скоро ответит.\n\nСообщение: {message}\n\n"
                           "Ответьте ему здесь: {link}\n\nЕсли клиент напишет снова, ассистент попробует ответить.",
        "limit_warning_subject": "Использовано 80% из {limit} разговоров этого месяца",
        "limit_warning_body": "Чат {business} использовал 80% из {limit} новых разговоров этого месяца.\n\n"
                              "Когда они закончатся, новые клиенты не смогут начать чат до 1-го числа следующего месяца. "
                              "Чтобы поднять лимит, свяжитесь с Nova.\n\nВаши разговоры: {dashboard}",
        "limit_subject": "Чат исчерпал {limit} разговоров в этом месяце",
        "limit_body": "Чат {business} достиг лимита: {limit} новых разговоров в этом месяце.\n\n"
                      "Новые клиенты не смогут начать чат до 1-го числа следующего месяца; начатые разговоры "
                      "продолжаются. Чтобы поднять лимит, свяжитесь с Nova.\n\nВаши разговоры: {dashboard}",
        "test_subject": "Nova: тестовое уведомление",
        "test_body": "Работает! Уведомления из чата {business} будут приходить сюда.",
        "none": "-",
    },
}


def email_configured():
    return bool((AppConfig.brevo_api_key or AppConfig.smtp_host) and AppConfig.smtp_from)


def whatsapp_configured():
    return bool(AppConfig.whatsapp_token and AppConfig.whatsapp_phone_number_id)


def _one_line(value, limit=300):
    """Customer text in a subject or a WhatsApp parameter: one line (no header injection), not too long.
    WhatsApp refuses parameters with new lines, tabs or more than 4 spaces in a row."""
    return re.sub(r"\s+", " ", str(value or "")).strip()[:limit]


def _html(body, language):
    """The email as HTML: Hebrew right to left (a plain-text email shows mixed Hebrew/English in the wrong order),
    links clickable. Customer text is escaped."""
    direction = "rtl" if language == "he" else "ltr"
    text = html.escape(body)
    text = re.sub(r"(https?://[^\s<]+)", r'<a href="\1" dir="ltr">\1</a>', text)
    text = text.replace("\n", "<br>")
    return (f'<div dir="{direction}" style="text-align:{"right" if direction == "rtl" else "left"};'
            f'font-family:Arial,Helvetica,sans-serif;font-size:15px;line-height:1.6;color:#1f1f1f">{text}</div>')


def _format_when(starts_at, language):
    return starts_at.strftime("%b %d, %Y %H:%M" if language == "en" else "%d.%m.%Y %H:%M")


class NotificationService:
    """Tells the business owner about new leads, bookings and customers who ask for a person."""

    def notify(self, business, event, conversation_id, **data):
        """Queues the notification and returns at once. Never raises: a failed email must not break the chat."""
        try:
            setting, template = EVENTS[event]["setting"], EVENTS[event]["template"]
            if setting and not business.get(setting):
                return
            email = (business.get("notify_email") or "").strip() if email_configured() else ""
            phone = (business.get("notify_whatsapp") or "").strip() if whatsapp_configured() and template else ""
            if not email and not phone:
                return
            try:
                _hourly.check(f"business-{business['id']}")
            except HTTPException:
                logger.warning("Business %s reached %s notifications this hour, skipped a %s",
                               business["id"], AppConfig.notify_hourly_limit, event)
                return

            language = business.get("notify_language") or "en"
            if "starts_at" in data:
                data["when"] = _format_when(data.pop("starts_at"), language)
            if "moved_from" in data:
                data["moved_from"] = _format_when(data["moved_from"], language)
            values = self._values(business, language, conversation_id, data)
            texts = TEXTS[language]
            if email:
                subject = _one_line(texts[f"{event}_subject"].format(**values), 150)
                body = texts[f"{event}_body"].format(**values)
                if "moved_from" in data:
                    body += "\n\n" + texts["booking_moved"].format(**values)
                _executor.submit(self._safe, self.send_email, email, subject, body, language)
            if phone:
                params = self._template_params(event, values)
                _executor.submit(self._safe, self.send_whatsapp, phone, template, language, params)
        except Exception:
            logger.exception("Could not queue a %s notification", event)

    def send_test(self, business):
        """Sends a test message right now on every channel the owner filled in.
        Returns {"email": result, "whatsapp": result}: "sent", "off" (no address / not set up on the server)
        or the error text."""
        language = business.get("notify_language") or "en"
        texts = TEXTS[language]
        results = {}

        email = (business.get("notify_email") or "").strip()
        if not email or not email_configured():
            results["email"] = "off"
        else:
            body = texts["test_body"].format(business=business["name"])
            results["email"] = self._try(self.send_email, email, texts["test_subject"], body, language)

        phone = (business.get("notify_whatsapp") or "").strip()
        if not phone or not whatsapp_configured():
            results["whatsapp"] = "off"
        else:
            # hello_world comes with every WhatsApp Business account: no approval needed for a test
            results["whatsapp"] = self._try(self.send_whatsapp, phone, "hello_world", "en_US", [])
        return results

    # ---------- channels ----------

    @staticmethod
    def send_email(to, subject, body, language="en"):
        """Sends the email as HTML with the plain text as a fallback."""
        html_body = _html(body, language)
        if AppConfig.brevo_api_key:
            NotificationService._send_email_brevo(to, subject, body, html_body)
            return
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = formataddr(("Nova", AppConfig.smtp_from))
        message["To"] = to
        message.set_content(body)
        message.add_alternative(html_body, subtype="html")

        if AppConfig.smtp_port == 465:
            server = smtplib.SMTP_SSL(AppConfig.smtp_host, AppConfig.smtp_port, timeout=15)
        else:
            server = smtplib.SMTP(AppConfig.smtp_host, AppConfig.smtp_port, timeout=15)
        with server:
            if AppConfig.smtp_port != 465 and server.has_extn("starttls"):
                server.starttls()
            if AppConfig.smtp_user:
                server.login(AppConfig.smtp_user, AppConfig.smtp_password or "")
            server.send_message(message)

    @staticmethod
    def _send_email_brevo(to, subject, body, html_body):
        """The same email through Brevo's HTTPS API (https://developers.brevo.com/reference/sendtransacemail)."""
        payload = {"sender": {"name": "Nova", "email": AppConfig.smtp_from}, "to": [{"email": to}],
                   "subject": subject, "textContent": body, "htmlContent": html_body}
        request = urllib.request.Request(
            "https://api.brevo.com/v3/smtp/email", data=json.dumps(payload).encode(), method="POST",
            headers={"api-key": AppConfig.brevo_api_key, "Content-Type": "application/json", "Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                response.read()
        except urllib.error.HTTPError as err:
            # Brevo explains what is wrong (sender not verified, bad key, ...); never log the key
            try:
                detail = json.loads(err.read())["message"]
            except Exception:
                detail = f"HTTP {err.code}"
            raise RuntimeError(f"Brevo: {detail}") from None

    @staticmethod
    def send_whatsapp(phone, template, language, params):
        """A template message through the WhatsApp Cloud API (a business may start a chat only with a template)."""
        template_body = {"name": template, "language": {"code": language}}
        if params:
            template_body["components"] = [{
                "type": "body",
                "parameters": [{"type": "text", "text": p} for p in params],
            }]
        payload = {"messaging_product": "whatsapp", "to": phone, "type": "template", "template": template_body}
        url = (f"https://graph.facebook.com/{AppConfig.whatsapp_api_version}/"
               f"{AppConfig.whatsapp_phone_number_id}/messages")
        request = urllib.request.Request(
            url, data=json.dumps(payload).encode(), method="POST",
            headers={"Authorization": f"Bearer {AppConfig.whatsapp_token}", "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                response.read()
        except urllib.error.HTTPError as err:
            # Meta explains what is wrong (unapproved template, number not allowed, ...); never log the token
            try:
                detail = json.loads(err.read())["error"]["message"]
            except Exception:
                detail = f"HTTP {err.code}"
            raise RuntimeError(f"WhatsApp: {detail}") from None

    # ---------- helpers ----------

    @staticmethod
    def _values(business, language, conversation_id, data):
        none = TEXTS[language]["none"]
        values = {k: (_one_line(v) or none) for k, v in data.items()}
        values.setdefault("note", none)
        values.setdefault("reason", none)
        values["business"] = _one_line(business["name"], 100)
        values["minutes"] = AppConfig.handoff_timeout_minutes
        values["link"] = f"{AppConfig.frontend_url}/dashboard/conversations?open={conversation_id}"
        values["dashboard"] = f"{AppConfig.frontend_url}/dashboard/conversations"
        return values

    @staticmethod
    def _template_params(event, v):
        """The {{1}}, {{2}}... values of the event's WhatsApp template, in the order of docs/WHATSAPP.md."""
        order = {
            "lead": ["business", "name", "phone", "note", "link"],
            "booking": ["business", "service", "when", "name", "phone", "link"],
            "handoff": ["business", "reason", "minutes", "link"],
        }[event]
        return [str(v[key]) for key in order]

    @staticmethod
    def _safe(send, *args):
        try:
            send(*args)
        except Exception as err:
            logger.error("Notification not sent (%s): %s", send.__name__, err)

    @staticmethod
    def _try(send, *args):
        try:
            send(*args)
            return "sent"
        except Exception as err:
            return str(err) or err.__class__.__name__
