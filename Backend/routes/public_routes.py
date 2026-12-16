import logging
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from logic.business_logic import BusinessLogic
from logic.chat_logic import ChatLogic
from logic.product_logic import ProductLogic
from logic.usage_logic import ChatLimitError, UsageLogic
from models.message_model import NewMessageModel
from services.notification_service import NotificationService
from services.rates_service import price_display
from services.reply_service import reply_to_customer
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


# POST /api/public/{slug}/conversations/{id}/messages - send a message, get the bot's reply.
# While a person from the business handles the chat, the bot is silent: assistant_message is null.
@router.post("/{slug}/conversations/{conversation_id}/messages", status_code=201,
             dependencies=[Depends(limit_chat)])
def send_message(slug: str, conversation_id: str, message: NewMessageModel, dal=Depends(get_dal)):
    business = get_existing_business(slug, dal)
    conversation = get_existing_conversation(business, conversation_id, ChatLogic(dal))
    try:
        return reply_to_customer(dal, business, conversation, message.content, message.timezone)
    except Exception:
        # The details go to the server log only: the customer sees a short "try again in a minute"
        logger.exception("The assistant could not answer (business %s)", business["id"])
        raise HTTPException(status_code=502, detail="The assistant is busy right now. Please try again in a minute.")
