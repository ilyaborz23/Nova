from fastapi import APIRouter, Depends, HTTPException, Response
from logic.business_logic import BusinessLogic
from logic.chat_logic import ChatLogic
from models.message_model import NewMessageModel
from services.assistant_service import AssistantService
from utils.dal import get_dal
from utils.rate_limit import limit_chat

# The customers' chat: no login. A business is found by its public slug,
# a conversation by its UUID, which only the customer's browser knows.
router = APIRouter(prefix="/api/public", tags=["public chat (customers)"])


def get_existing_business(slug, dal):
    business = BusinessLogic(dal).get_by_slug(slug)
    if not business:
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
        "brand_color": b["brand_color"],
        "language": b["widget_language"],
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
@router.post("/{slug}/conversations", status_code=201, dependencies=[Depends(limit_chat)])
def create_conversation(slug: str, dal=Depends(get_dal)):
    business = get_existing_business(slug, dal)
    return ChatLogic(dal).create_conversation(business["id"])


# GET /api/public/{slug}/conversations/{id}/messages - restore the chat after a page reload
@router.get("/{slug}/conversations/{conversation_id}/messages")
def get_messages(slug: str, conversation_id: str, dal=Depends(get_dal)):
    business = get_existing_business(slug, dal)
    logic = ChatLogic(dal)
    if not logic.get_conversation(business["id"], conversation_id):
        raise HTTPException(status_code=404, detail="Conversation not found")
    return logic.get_messages(conversation_id)


# POST /api/public/{slug}/conversations/{id}/messages - send a message, get the bot's reply
@router.post("/{slug}/conversations/{conversation_id}/messages", status_code=201,
             dependencies=[Depends(limit_chat)])
def send_message(slug: str, conversation_id: str, message: NewMessageModel, dal=Depends(get_dal)):
    business = get_existing_business(slug, dal)
    logic = ChatLogic(dal)
    if not logic.get_conversation(business["id"], conversation_id):
        raise HTTPException(status_code=404, detail="Conversation not found")

    history = logic.get_history(conversation_id)
    history.append({"role": "user", "content": message.content})

    try:
        reply = AssistantService(dal).answer(business, conversation_id, history)
    except Exception as err:
        raise HTTPException(status_code=502, detail=f"The assistant is unavailable: {err}")

    # Both messages are saved only after the bot answered,
    # so a failed call leaves no unanswered message in the database.
    user_message = logic.add_message(conversation_id, "user", message.content)
    assistant_message = logic.add_message(conversation_id, "assistant", reply)
    logic.set_title_if_new(conversation_id, message.content)

    return {"user_message": user_message, "assistant_message": assistant_message}
