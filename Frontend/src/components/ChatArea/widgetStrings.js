// Texts of the customer chat, in the language the business chose for its widget
export const widgetStrings = {
  en: {
    dir: "ltr",
    online: "Online",
    placeholder: "Type a message…",
    newChat: "New chat",
    close: "Close",
    send: "Send",
    greeting: (name) => `Hi! 😊 I'm the ${name} virtual assistant. How can I help you?`,
    poweredBy: "Powered by",
    notFound: "Chat not found",
    notFoundText: "Check the link and try again.",
    team: (name) => (name ? `${name} team` : "Team"),
    humanMode: "A person from the team is answering you here",
    chatLimit: "The chat is not available right now. Please contact the business directly.",
  },
  he: {
    dir: "rtl",
    online: "זמינים עכשיו",
    placeholder: "כתבו הודעה…",
    newChat: "שיחה חדשה",
    close: "סגירה",
    send: "שליחה",
    greeting: (name) => `היי! 😊 כאן העוזר הווירטואלי של ${name}. איך אפשר לעזור?`,
    poweredBy: "מופעל על ידי",
    notFound: "הצ'אט לא נמצא",
    notFoundText: "בדקו את הקישור ונסו שוב.",
    team: (name) => (name ? `הצוות של ${name}` : "הצוות"),
    humanMode: "נציג מהצוות עונה לכם כאן",
    chatLimit: "הצ'אט לא זמין כרגע. אפשר לפנות לעסק ישירות.",
  },
  ru: {
    dir: "ltr",
    online: "В сети",
    placeholder: "Напишите сообщение…",
    newChat: "Новый чат",
    close: "Закрыть",
    send: "Отправить",
    greeting: (name) => `Здравствуйте! 😊 Я виртуальный помощник ${name}. Чем могу помочь?`,
    poweredBy: "Работает на",
    notFound: "Чат не найден",
    notFoundText: "Проверьте ссылку и попробуйте снова.",
    team: (name) => (name ? `Команда ${name}` : "Команда"),
    humanMode: "Вам отвечает сотрудник",
    chatLimit: "Чат сейчас недоступен. Пожалуйста, свяжитесь с компанией напрямую.",
  },
};

export const DEFAULT_BRAND_COLOR = "#6d4aff";

// The business's icon URL from the API (relative) -> absolute, or null
export function avatarSrc(avatarUrl) {
  return avatarUrl ? `${import.meta.env.VITE_API_URL}${avatarUrl}` : null;
}
