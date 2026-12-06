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
  },
};

export const DEFAULT_BRAND_COLOR = "#6d4aff";

// The business's icon URL from the API (relative) -> absolute, or null
export function avatarSrc(avatarUrl) {
  return avatarUrl ? `${import.meta.env.VITE_API_URL}${avatarUrl}` : null;
}
