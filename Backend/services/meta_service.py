"""Meta's APIs for customers' chats: WhatsApp Cloud API and Instagram API with Instagram Login.
Only HTTP and formats are here; who gets which message is decided in ChannelService."""
import hashlib
import hmac
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from utils.app_config import AppConfig

WHATSAPP_API = "https://graph.facebook.com"
INSTAGRAM_API = "https://graph.instagram.com"
INSTAGRAM_SCOPES = "instagram_business_basic,instagram_business_manage_messages"


class MetaError(Exception):
    """What Meta answered, in words the owner may see (never a token)."""


def instagram_configured():
    return bool(AppConfig.instagram_app_id and AppConfig.instagram_app_secret and AppConfig.meta_verify_token)


def whatsapp_configured():
    return bool(AppConfig.meta_app_secret and AppConfig.meta_verify_token)


def whatsapp_signup():
    """What the dashboard needs to open Meta's window, or None: then only a Nova admin connects numbers."""
    if not whatsapp_configured() or not AppConfig.meta_app_id or not AppConfig.meta_signup_config_id:
        return None
    return {"app_id": AppConfig.meta_app_id, "config_id": AppConfig.meta_signup_config_id,
            "version": AppConfig.meta_api_version}


def _request(url, token=None, body=None, form=None):
    """GET, or POST when there is a JSON `body` or a `form`. Returns the JSON answer, raises MetaError."""
    headers = {"Accept": "application/json"}
    data = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if body is not None:
        data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
    elif form is not None:
        data, headers["Content-Type"] = urllib.parse.urlencode(form).encode(), "application/x-www-form-urlencoded"
    request = urllib.request.Request(url, data=data, headers=headers, method="GET" if data is None else "POST")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read(1_000_000) or b"{}")
    except urllib.error.HTTPError as err:
        try:
            answer = json.loads(err.read())
            detail = answer["error"]["message"] if isinstance(answer.get("error"), dict) else answer["error_message"]
        except Exception:
            detail = f"HTTP {err.code}"
        raise MetaError(f"Meta: {detail}") from None
    except (OSError, ValueError):
        # The address may hold a token: it is not part of the message
        raise MetaError("Meta did not answer. Try again in a minute.") from None


# ---------- webhook ----------

def valid_signature(body, header):
    """True if Meta signed this request. Instagram has its own app secret, so either of the two may sign."""
    given = (header or "").removeprefix("sha256=")
    secrets = [s for s in (AppConfig.meta_app_secret, AppConfig.instagram_app_secret) if s]
    return any(hmac.compare_digest(hmac.new(s.encode(), body, hashlib.sha256).hexdigest().encode(), given.encode())
               for s in secrets)


def _item(kind, channel, account, user, message_id, text=None, media=None, name=None):
    return {"kind": kind, "channel": channel, "account": str(account), "user": str(user), "id": str(message_id),
            "text": text, "media": media, "name": name}


def _whatsapp_items(entry):
    for change in entry.get("changes") or []:
        value = change.get("value") or {}
        account = (value.get("metadata") or {}).get("phone_number_id")
        if change.get("field") == "smb_message_echoes" and account:
            # The owner answered in the WhatsApp Business app on their phone
            for m in value.get("message_echoes") or []:
                user, kind = m.get("to") or m.get("to_user_id"), m.get("type")
                if user and m.get("id") and kind not in ("reaction", "system", "unsupported", "revoke", "edit"):
                    content = m.get(kind) if isinstance(m.get(kind), dict) else {}
                    text = content.get("body") or content.get("caption")
                    yield _item("echo", "whatsapp", account, user, m["id"], text, None if text else kind)
            continue
        if change.get("field") != "messages" or not account:
            continue
        names = {}
        for contact in value.get("contacts") or []:
            for key in (contact.get("wa_id"), contact.get("user_id")):
                if key:
                    names[key] = (contact.get("profile") or {}).get("name")
        for m in value.get("messages") or []:
            # People with a WhatsApp username may hide their number: then there is only a user id
            user, kind = m.get("from") or m.get("from_user_id"), m.get("type")
            if not user or not m.get("id") or m.get("group_id") or kind in ("reaction", "system", "unsupported"):
                continue
            text = None
            if kind == "text":
                text = (m.get("text") or {}).get("body")
            elif kind == "button":
                text = (m.get("button") or {}).get("text")
            elif kind == "interactive":
                answer = m.get("interactive") or {}
                text = (answer.get("button_reply") or answer.get("list_reply") or {}).get("title")
            elif isinstance(m.get(kind), dict):
                text = m[kind].get("caption")
            yield _item("message", "whatsapp", account, user, m["id"], text, None if text else kind, names.get(user))
        for status in value.get("statuses") or []:
            if status.get("status") == "failed":
                error = (status.get("errors") or [{}])[0]
                yield _item("failed", "whatsapp", account, status.get("recipient_id") or "", status.get("id") or "",
                            error.get("message") or error.get("title") or "A message was not delivered")


def _instagram_items(entry):
    for event in entry.get("messaging") or []:
        m = event.get("message") or {}
        sender, recipient = (event.get("sender") or {}).get("id"), (event.get("recipient") or {}).get("id")
        if not m.get("mid") or not sender or not recipient or m.get("is_deleted") or m.get("is_self"):
            continue
        attachments = m.get("attachments") or []
        media = None if m.get("text") else (attachments[0].get("type") if attachments else "message")
        if m.get("is_echo"):  # sent by the business: by Nova, or by the owner in the Instagram app
            yield _item("echo", "instagram", sender, recipient, m["mid"], m.get("text"), media)
        else:
            yield _item("message", "instagram", recipient, sender, m["mid"], m.get("text"), media)


def parse_webhook(payload):
    """Meta's request as a flat list of items: {kind: message | echo | failed, channel, account, user, id, text,
    media, name}. `account` is our side (a phone number id / an Instagram account id), `user` is the customer."""
    read = {"whatsapp_business_account": _whatsapp_items, "instagram": _instagram_items}.get(payload.get("object"))
    return [item for entry in payload.get("entry") or [] for item in read(entry)] if read else []


# ---------- sending ----------

def can_tap(options, channel):
    """True if these answers fit the app's own buttons (Meta refuses longer ones); else they are written as text."""
    longest = max((len(o) for o in options), default=0)
    if channel == "whatsapp":  # up to 3 buttons, or a list of up to 10 rows
        return 0 < longest <= 20 and len(options) <= 3 or 0 < longest <= 24 and len(options) <= 10
    return 0 < longest <= 20 and len(options) <= 13


def _whatsapp_content(text, options, list_label):
    if not options:
        return {"type": "text", "text": {"body": text, "preview_url": True}}
    if len(options) <= 3 and all(len(o) <= 20 for o in options):
        action = {"buttons": [{"type": "reply", "reply": {"id": f"choice-{i}", "title": o}}
                              for i, o in enumerate(options)]}
        return {"type": "interactive", "interactive": {"type": "button", "body": {"text": text}, "action": action}}
    action = {"button": list_label, "sections": [
        {"title": list_label, "rows": [{"id": f"choice-{i}", "title": o} for i, o in enumerate(options)]}]}
    return {"type": "interactive", "interactive": {"type": "list", "body": {"text": text}, "action": action}}


def send_text(channel, account, token, user, text, options=None, list_label="Choose"):
    """Sends one message to the customer, with `options` (labels that can_tap) as buttons under it.
    A tap comes back as a message with the label. Returns Meta's id of the message."""
    version = AppConfig.meta_api_version
    if channel == "whatsapp":
        to = {"to": user} if user.isdigit() else {"recipient": user}
        answer = _request(f"{WHATSAPP_API}/{version}/{account}/messages", token, {
            "messaging_product": "whatsapp", "recipient_type": "individual", **to,
            **_whatsapp_content(text, options, list_label)})
        return (answer.get("messages") or [{}])[0].get("id")
    message = {"text": text}
    if options:
        message["quick_replies"] = [{"content_type": "text", "title": o, "payload": f"choice-{i}"}
                                    for i, o in enumerate(options)]
    answer = _request(f"{INSTAGRAM_API}/{version}/{account}/messages", token,
                      {"recipient": {"id": user}, "message": message})
    return answer.get("message_id")


def plain_text(markdown, channel):
    """The bot's Markdown as these apps show it: WhatsApp knows *bold*, Instagram knows nothing."""
    bold = r"*\1*" if channel == "whatsapp" else r"\1"
    text = re.sub(r"!?\[([^\]]+)\]\((https?://[^)\s]+)\)",
                  lambda m: m[2] if m[1] == m[2] else f"{m[1]}: {m[2]}", markdown or "")
    text = re.sub(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*$", lambda m: f"**{m[1].replace('**', '')}**", text, flags=re.M)
    text = re.sub(r"^(\s*)[-*+]\s+", r"\1• ", text, flags=re.M)
    text = re.sub(r"\*\*(.+?)\*\*", bold, text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def tap_options(cards, channel):
    """The answers to show as the app's own buttons, or []."""
    options = [o["label"] for c in cards or [] if c["type"] == "choices" for o in c["options"]]
    return options if can_tap(options, channel) else []


def cards_text(cards, with_options=True):
    """Product cards and answer buttons, written as text. with_options=False: the answers are real buttons."""
    parts = []
    for card in cards or []:
        if card["type"] == "products":
            for p in card["items"]:
                price = f" - {p['price']:g} {card['currency']}" if p["price"] is not None else ""
                parts.append("\n".join(x for x in (f"{p['title']}{price}", p["url"]) if x))
            if card.get("reason"):
                parts.append(card["reason"])
        elif card["type"] == "choices":
            options = "\n".join(f"• {o['label']}" for o in card["options"]) if with_options else None
            parts.append("\n".join(x for x in (card.get("question"), options) if x))
    return "\n\n".join(parts)


def split_text(text, channel, with_buttons=False):
    """Parts that fit one message: Instagram takes 1000 bytes (about 500 Hebrew letters), WhatsApp 4096 characters.
    (1024 when the message has buttons). Cut at a paragraph, a line, a sentence or a word when possible."""
    limit, size = (1000 if with_buttons else 4000, len) if channel == "whatsapp" else (1000, lambda s: len(s.encode()))
    parts, rest = [], text.strip()
    while size(rest) > limit:
        end = min(len(rest), limit)
        while size(rest[:end]) > limit:
            end -= 1
        for mark in ("\n\n", "\n", ". ", " "):
            cut = rest.rfind(mark, end // 3, end)
            if cut > 0:
                end = cut + len(mark.rstrip())
                break
        parts.append(rest[:end].strip())
        rest = rest[end:].strip()
    return [p for p in (*parts, rest) if p]


# ---------- connecting ----------

def whatsapp_connect(phone_number_id, account_id, token):
    """Checks the number and asks Meta to send its messages to Nova. Returns the number, e.g. "+1 555 176 5484"."""
    version = AppConfig.meta_api_version
    number = _request(f"{WHATSAPP_API}/{version}/{phone_number_id}?fields=display_phone_number", token)
    _request(f"{WHATSAPP_API}/{version}/{account_id}/subscribed_apps", token, {})
    return number.get("display_phone_number") or phone_number_id


def _signup_pin(phone_number_id):
    """The number's two-step PIN at Meta. Always the same for a number, so it can be connected again later."""
    digest = hmac.new((AppConfig.totp_encryption_key or "").encode(), f"whatsapp-pin-{phone_number_id}".encode(),
                      hashlib.sha256).hexdigest()
    return f"{int(digest, 16) % 1_000_000:06d}"


def whatsapp_signup_token(code):
    """The code from Meta's window (good for 5 minutes) -> (the business's token, when it ends or None)."""
    answer = _request(f"{WHATSAPP_API}/{AppConfig.meta_api_version}/oauth/access_token?" + urllib.parse.urlencode({
        "client_id": AppConfig.meta_app_id, "client_secret": AppConfig.meta_app_secret, "code": code}))
    if not answer.get("access_token"):
        raise MetaError("Meta gave no access. Connect again.")
    return answer["access_token"], _expires(answer) if answer.get("expires_in") else None


def whatsapp_signup_number(account_id, phone_number_id, token):
    """(phone number id, the number as people write it). Asked with the owner's own token, so nobody can
    connect a number that is not theirs. `phone_number_id` may be missing: then the account's only number."""
    numbers = _request(f"{WHATSAPP_API}/{AppConfig.meta_api_version}/{account_id}/phone_numbers"
                       "?fields=id,display_phone_number&limit=100", token).get("data") or []
    found = [n for n in numbers if n["id"] == phone_number_id] if phone_number_id else numbers
    if len(found) != 1:
        raise MetaError("Meta did not say which number to connect. Connect again and choose one number.")
    return found[0]["id"], found[0].get("display_phone_number") or found[0]["id"]


def whatsapp_signup_finish(account_id, phone_number_id, token, in_phone_app):
    """Meta sends the number's messages to Nova from now on. A number that stays in the WhatsApp Business app
    is registered already."""
    version = AppConfig.meta_api_version
    if not in_phone_app:
        _request(f"{WHATSAPP_API}/{version}/{phone_number_id}/register", token,
                 {"messaging_product": "whatsapp", "pin": _signup_pin(phone_number_id)})
    _request(f"{WHATSAPP_API}/{version}/{account_id}/subscribed_apps", token, {})


def instagram_redirect_uri():
    return f"{AppConfig.backend_url}/api/integrations/instagram/callback"


def instagram_auth_url(state):
    return "https://www.instagram.com/oauth/authorize?" + urllib.parse.urlencode({
        "client_id": AppConfig.instagram_app_id, "redirect_uri": instagram_redirect_uri(),
        "response_type": "code", "scope": INSTAGRAM_SCOPES, "state": state})


def _expires(answer):
    """When the token ends, in UTC without a time zone (as the DB keeps it)."""
    end = datetime.now(timezone.utc) + timedelta(seconds=int(answer.get("expires_in") or 5_184_000))
    return end.replace(tzinfo=None)


def instagram_connect(code):
    """The code from Instagram's page -> (account id, @username, token for 60 days, when it ends)."""
    short = _request("https://api.instagram.com/oauth/access_token", form={
        "client_id": AppConfig.instagram_app_id, "client_secret": AppConfig.instagram_app_secret,
        "grant_type": "authorization_code", "redirect_uri": instagram_redirect_uri(), "code": code})
    short = (short.get("data") or [short])[0]
    if not short.get("access_token"):
        raise MetaError("Instagram gave no access. Connect again.")
    long = _request(f"{INSTAGRAM_API}/access_token?" + urllib.parse.urlencode({
        "grant_type": "ig_exchange_token", "client_secret": AppConfig.instagram_app_secret,
        "access_token": short["access_token"]}))
    token = long.get("access_token")
    if not token:
        raise MetaError("Instagram gave no access. Connect again.")
    me = _request(f"{INSTAGRAM_API}/{AppConfig.meta_api_version}/me?fields=user_id,username", token)
    if not me.get("user_id"):
        raise MetaError("Instagram did not say which account this is. Is it a professional account?")
    return str(me["user_id"]), f"@{me.get('username') or me['user_id']}", token, _expires(long)


def instagram_subscribe(account, token):
    """From now on Instagram sends this account's messages to Nova."""
    _request(f"{INSTAGRAM_API}/{AppConfig.meta_api_version}/{account}/subscribed_apps", token,
             form={"subscribed_fields": "messages"})


def instagram_refresh(token):
    """(the token for 60 more days, when it ends)"""
    answer = _request(f"{INSTAGRAM_API}/refresh_access_token?" + urllib.parse.urlencode({
        "grant_type": "ig_refresh_token", "access_token": token}))
    if not answer.get("access_token"):
        raise MetaError("Instagram did not renew the access. Connect again.")
    return answer["access_token"], _expires(answer)


def instagram_name(user, token):
    """The customer's name or @username, or None."""
    try:
        profile = _request(f"{INSTAGRAM_API}/{AppConfig.meta_api_version}/{user}?fields=name,username", token)
        return profile.get("name") or profile.get("username")
    except MetaError:
        return None
