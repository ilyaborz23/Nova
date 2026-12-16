"""One customer message -> what is saved and what the bot answers.
The same for the site's chat, WhatsApp and Instagram."""
from logic.chat_logic import ChatLogic
from services.assistant_service import AssistantService
from utils.app_config import AppConfig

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


def reply_to_customer(dal, business, conversation, content, timezone=None, channel_note=None):
    """{"user_message", "assistant_message", "mode"}. While a person handles the chat, the bot is silent:
    assistant_message is None. Raises if the bot could not answer (then nothing is saved)."""
    logic = ChatLogic(dal)
    conversation_id = conversation["id"]
    notes = [channel_note] if channel_note else []
    if conversation["mode"] == "human":
        waited = logic.customer_waiting_seconds(conversation_id)
        if waited is None or waited < AppConfig.handoff_timeout_minutes * 60:
            # A person answers: just save the message, the owner sees it in the dashboard
            user_message = logic.add_message(conversation_id, "user", content)
            logic.mark_waiting(conversation_id)
            logic.set_title_if_new(conversation_id, content)
            return {"user_message": user_message, "assistant_message": None, "mode": "human"}
        # The customer waited too long: the bot answers again
        logic.resume_bot_after_timeout(conversation_id)
        notes.append(NOBODY_ANSWERED)

    # A very long chat: the bot stops answering (every answer resends the history to Gemini)
    if logic.count_customer_messages(conversation_id) >= AppConfig.chat_message_limit:
        user_message = logic.add_message(conversation_id, "user", content)
        reply = LONG_CHAT_REPLY.get(business["widget_language"], LONG_CHAT_REPLY["en"])
        assistant_message = logic.add_message(conversation_id, "assistant", reply)
        return {"user_message": user_message, "assistant_message": assistant_message, "mode": "bot"}

    history = logic.get_history(conversation_id)
    history.append({"role": "user", "content": content})
    reply, cards = AssistantService(dal).answer(business, conversation_id, history, " ".join(notes) or None, timezone)

    # Both messages are saved only after the bot answered,
    # so a failed call leaves no unanswered message in the database.
    user_message = logic.add_message(conversation_id, "user", content)
    assistant_message = logic.add_message(conversation_id, "assistant", reply, cards)
    logic.set_title_if_new(conversation_id, content)

    # The bot may have passed the chat to a person (request_human) while answering
    mode = logic.get_conversation(business["id"], conversation_id)["mode"]
    return {"user_message": user_message, "assistant_message": assistant_message, "mode": mode}
