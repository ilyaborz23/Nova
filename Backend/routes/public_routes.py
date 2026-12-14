import logging
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from logic.business_logic import BusinessLogic
from logic.chat_logic import ChatLogic
from logic.product_logic import ProductLogic
from logic.usage_logic import ChatLimitError, UsageLogic
from models.message_model import NewMessageModel
from services.assistant_service import AssistantService
from services.notification_service import NotificationService
from services.rates_service import price_display
from utils.app_config import AppConfig
from utils.dal import get_dal
from utils.rate_limit import limit_chat

logger = logging.getLogger("nova.chat")

# The customers' chat: no login. A business is found by its public slug,
# a conversation by its UUID, which only the customer's browser knows.
router = APIRouter(prefix="/api/public", tags=["public chat (customers)"])


def get_existing_business(slug, dal):
    business = BusinessLogic(dal).get_by_slug(slug)
    if not business or not business["is_active"]:  # a blocked business has no chat
        raise HTTPException(status_code=404, detail="Business not found")
    return business


# GET /api/public/{slug} - what the chat window and the chat button show
@router.get("/{slug}")
def get_business_card(slug: str, dal=Depends(get_dal)):
    b = get_existing_business(slug, dal)
    return {
        "slug": b["slug"],
        "name": b["name"],
        "greeting": b["greeting"],
        "bot_name": b["bot_name"],
        "tagline": b["tagline"],
        "quick_replies": b["quick_replies"],
        # The main button above the message box, or null
        "cta": {"label": b["cta_label"], "url": b["cta_url"]} if b["cta_label"] and b["cta_url"] else None,
        "brand_color": b["brand_color"],
        # chat background, assistant bubble color, corner shape, button side
        "theme": b["widget_theme"],
        "language": b["widget_language"],
        # The business's online store: the chat's product cards add to its cart (when the chat runs on its site)
        "shop": {"platform": b["shop_platform"], "url": b["shop_url"]} if b["shop_url"] else None,
        "currency": b["currency"],
        # False on the social plan (WhatsApp / Instagram / Messenger only): widget.js shows no chat button
        "site_chat": b["features"]["site_chat"],
        # The version in the URL changes with every new icon, so browsers may cache it for long
        "avatar_url": f"/api/public/{b['slug']}/avatar?v={b['avatar_version']}" if b["has_avatar"] else None,
    }


# GET /api/public/{slug}/avatar - the business's chat icon
@router.get("/{slug}/avatar")
def get_avatar(slug: str, dal=Depends(get_dal)):
    avatar = BusinessLogic(dal).get_avatar(slug)
    if not avatar:
        raise HTTPException(status_code=404, detail="No icon")
    data, content_type = avatar
    return Response(content=data, media_type=content_type, headers={
        "Cache-Control": "public, max-age=86400",
        "X-Content-Type-Options": "nosniff",
    })


# POST /api/public/{slug}/conversations - a customer starts a chat
# 403 when the business used up this month's chats (the widget shows its own text for it).
@router.post("/{slug}/conversations", status_code=201, dependencies=[Depends(limit_chat)])
def create_conversation(slug: str, dal=Depends(get_dal)):
    business = get_existing_business(slug, dal)
    try:
        if UsageLogic(dal).check_new_chat(business):  # 80% of the month's chats used: warn the owner once
            NotificationService().notify(business, "limit_warning", None, limit=UsageLogic.limit(business))
    except ChatLimitError as err:
        if err.first_time:
            NotificationService().notify(business, "limit", None, limit=UsageLogic.limit(business))
        raise HTTPException(status_code=403, detail="This chat has reached its limit for this month.")
    return ChatLogic(dal).create_conversation(business["id"])


def get_existing_conversation(business, conversation_id, logic):
    conversation = logic.get_conversation(business["id"], conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation


# GET /api/public/{slug}/conversations/{id}/messages - restore the chat after a page reload
@router.get("/{slug}/conversations/{conversation_id}/messages")
def get_messages(slug: str, conversation_id: str, dal=Depends(get_dal)):
    business = get_existing_business(slug, dal)
    logic = ChatLogic(dal)
    get_existing_conversation(business, conversation_id, logic)
    return logic.get_messages(conversation_id)


# GET /api/public/{slug}/conversations/{id}/updates?after={message id}
# The chat asks every few seconds: who answers now (bot / person), the messages newer than `after`,
# and how long the customer has been waiting for a person.
@router.get("/{slug}/conversations/{conversation_id}/updates")
def get_updates(slug: str, conversation_id: str, after: int = Query(0, ge=0), dal=Depends(get_dal)):
    business = get_existing_business(slug, dal)
    logic = ChatLogic(dal)
    conversation = get_existing_conversation(business, conversation_id, logic)
    return {
        "mode": conversation["mode"],
        "waiting_seconds": logic.customer_waiting_seconds(conversation_id),
        "handoff_timeout_seconds": AppConfig.handoff_timeout_minutes * 60,
        "messages": logic.get_messages(conversation_id, after),
    }


# POST /api/public/{slug}/conversations/{id}/bot - nobody from the team answered: the customer goes back to the bot
@router.post("/{slug}/conversations/{conversation_id}/bot", dependencies=[Depends(limit_chat)])
def back_to_bot(slug: str, conversation_id: str, dal=Depends(get_dal)):
    business = get_existing_business(slug, dal)
    logic = ChatLogic(dal)
    get_existing_conversation(business, conversation_id, logic)
    logic.resume_bot_after_timeout(conversation_id)  # the owner still sees that the customer waited
    return {"mode": "bot"}


# GET /api/public/{slug}/products/{id}/similar - "Similar items" under a product card
@router.get("/{slug}/products/{product_id}/similar", dependencies=[Depends(limit_chat)])
def similar_products(slug: str, product_id: int, dal=Depends(get_dal)):
    business = get_existing_business(slug, dal)
    items = ProductLogic(dal).similar(business["id"], product_id)
    if items is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return {"type": "products", "items": items, "recommended": None, "reason": None, "currency": business["currency"],
            "display": price_display(business)}


NOBODY_ANSWERED = (
    "The customer asked for a person, but nobody from the team has replied yet. Apologize briefly, "
    "help them yourself as well as you can, and offer to take their name and phone so the team calls back. "
    "Do not call request_human again in this answer."
)


# The bot's answer once a chat reached CHAT_MESSAGE_LIMIT customer messages, in the widget's language
LONG_CHAT_REPLY = {
    "en": "This chat has become very long. Please tap “New chat” at the top to continue, "
          "or leave your request with the team directly.",
    "he": "השיחה הזו התארכה מאוד. כדי להמשיך, לחצו על “שיחה חדשה” למעלה, "
          "או פנו ישירות לצוות.",
    "ru": "Этот чат стал слишком длинным. Чтобы продолжить, нажмите «Новый чат» вверху "
          "или свяжитесь с командой напрямую.",
}


# POST /api/public/{slug}/conversations/{id}/messages - send a message, get the bot's reply.
# While a person from the business handles the chat, the bot is silent: assistant_message is null.
@router.post("/{slug}/conversations/{conversation_id}/messages", status_code=201,
             dependencies=[Depends(limit_chat)])
def send_message(slug: str, conversation_id: str, message: NewMessageModel, dal=Depends(get_dal)):
    business = get_existing_business(slug, dal)
    logic = ChatLogic(dal)
    conversation = get_existing_conversation(business, conversation_id, logic)

    note = None
    if conversation["mode"] == "human":
        waited = logic.customer_waiting_seconds(conversation_id)
        if waited is None or waited < AppConfig.handoff_timeout_minutes * 60:
            # A person answers: just save the message, the owner sees it in the dashboard
            user_message = logic.add_message(conversation_id, "user", message.content)
            logic.mark_waiting(conversation_id)
            logic.set_title_if_new(conversation_id, message.content)
            return {"user_message": user_message, "assistant_message": None, "mode": "human"}
        # The customer waited too long: the bot answers again
        logic.resume_bot_after_timeout(conversation_id)
        note = NOBODY_ANSWERED

    # A very long chat: the bot stops answering (every answer resends the history to Gemini)
    if logic.count_customer_messages(conversation_id) >= AppConfig.chat_message_limit:
        user_message = logic.add_message(conversation_id, "user", message.content)
        reply = LONG_CHAT_REPLY.get(business["widget_language"], LONG_CHAT_REPLY["en"])
        assistant_message = logic.add_message(conversation_id, "assistant", reply)
        return {"user_message": user_message, "assistant_message": assistant_message, "mode": "bot"}

    history = logic.get_history(conversation_id)
    history.append({"role": "user", "content": message.content})

    try:
        reply, cards = AssistantService(dal).answer(business, conversation_id, history, note, message.timezone)
    except Exception:
        # The details go to the server log only: the customer sees a short "try again in a minute"
        logger.exception("The assistant could not answer (business %s)", business["id"])
        raise HTTPException(status_code=502, detail="The assistant is busy right now. Please try again in a minute.")

    # Both messages are saved only after the bot answered,
    # so a failed call leaves no unanswered message in the database.
    user_message = logic.add_message(conversation_id, "user", message.content)
    assistant_message = logic.add_message(conversation_id, "assistant", reply, cards)
    logic.set_title_if_new(conversation_id, message.content)

    # The bot may have passed the chat to a person (request_human) while answering
    mode = logic.get_conversation(business["id"], conversation_id)["mode"]
    return {"user_message": user_message, "assistant_message": assistant_message, "mode": mode}
