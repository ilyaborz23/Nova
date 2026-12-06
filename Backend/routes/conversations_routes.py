from fastapi import APIRouter, HTTPException
from logic.chat_logic import ChatLogic
from models.message_model import NewMessageModel
from services.llm_service import LLMService

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


def get_existing_conversation(logic, conversation_id):
    conversation = logic.get_conversation(conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail=f"Conversation {conversation_id} not found")
    return conversation


# GET /api/conversations - all conversations
@router.get("")
def get_all_conversations():
    logic = ChatLogic()
    try:
        return logic.get_all_conversations()
    finally:
        logic.close()


# POST /api/conversations - start a new conversation
@router.post("", status_code=201)
def create_conversation():
    logic = ChatLogic()
    try:
        return logic.create_conversation()
    finally:
        logic.close()


# GET /api/conversations/{conversation_id}/messages - all messages of one conversation
@router.get("/{conversation_id}/messages")
def get_messages(conversation_id: str):
    logic = ChatLogic()
    try:
        get_existing_conversation(logic, conversation_id)
        return logic.get_messages(conversation_id)
    finally:
        logic.close()


# POST /api/conversations/{conversation_id}/messages - send a message, get the chat's reply
@router.post("/{conversation_id}/messages", status_code=201)
def send_message(conversation_id: str, message: NewMessageModel):
    logic = ChatLogic()
    try:
        get_existing_conversation(logic, conversation_id)

        history = logic.get_history(conversation_id)
        history.append({"role": "user", "content": message.content})

        try:
            reply = LLMService().get_reply(history)
        except Exception as err:
            raise HTTPException(status_code=502, detail=f"LLM error: {err}")

        # Both messages are saved only after the LLM answered,
        # so a failed call leaves no unanswered message in the database.
        user_message = logic.add_message(conversation_id, "user", message.content)
        assistant_message = logic.add_message(conversation_id, "assistant", reply)
        logic.set_title_if_new(conversation_id, message.content)

        return {"user_message": user_message, "assistant_message": assistant_message}
    finally:
        logic.close()
