import LegalDoc from "./LegalDoc";

// Privacy policy (/privacy). A DRAFT written from what Nova really does: have a lawyer check it before launch,
// and keep it true when Nova changes (new data, new services that receive data).
const UPDATED = "2026-12-14";

const DOCS = {
  he: {
    title: "מדיניות פרטיות",
    updatedLabel: "עדכון אחרון",
    intro: [
      "Nova מספקת לעסקים עוזר AI לאתר: צ'אט שעונה ללקוחות, אוסף פרטי התקשרות וקובע תורים. " +
        "מדיניות זו מסבירה איזה מידע נאסף בשירות, למה, עם מי הוא משותף ומה הזכויות שלכם.",
      "לעניין המידע של לקוחות העסק (מי שכותב בצ'אט באתר של עסק), העסק הוא האחראי על המידע ו-Nova " +
        "מעבדת אותו עבורו ולפי הוראותיו. פניות לגבי מידע כזה כדאי להפנות קודם לעסק עצמו.",
    ],
    sections: [
      {
        title: "איזה מידע נאסף",
        list: [
          "בעלי עסקים: כתובת דוא\"ל, סיסמה (נשמרת מוצפנת ב-bcrypt, לא ניתן לקרוא אותה), פרטי העסק (שם, שירותים, מחירים, שעות, לוגו), הטקסט של קבצים שהועלו (הקובץ עצמו לא נשמר, רק הטקסט שלו), כתובת האתר שנקרא, קטלוג המוצרים (בחנות), פרטי ההתראות (דוא\"ל), חיבורים שהוגדרו (Google Calendar, Webhook) ומפתח האימות הדו-שלבי (נשמר מוצפן).",
          "לקוחות של עסקים שכותבים בצ'אט: תוכן ההודעות, ואם בחרו למסור – שם, טלפון ופרטי תור. Nova לא מבקשת מהם מידע נוסף.",
          "מידע טכני: אזור הזמן של הדפדפן (כדי לציין שעות נכון), וכתובת IP שנרשמת ביומני השרת לצורכי אבטחה.",
        ],
      },
      {
        title: "למה המידע משמש",
        list: [
          "כדי להפעיל את השירות: לענות ללקוחות, לשמור לידים ותורים ולהציג אותם לבעל העסק.",
          "כדי לשלוח לבעל העסק התראות על לידים, תורים ובקשות לשיחה עם נציג.",
          "כדי לאבטח את השירות ולמנוע שימוש לרעה (למשל הגבלת קצב פניות).",
          "המידע לא נמכר ולא משמש לפרסום.",
        ],
      },
      {
        title: "עם מי המידע משותף",
        text: ["רק עם ספקים שבלעדיהם השירות לא עובד, ורק במידה הדרושה:"],
        list: [
          "Google (Gemini) – ניתוח ההודעות ומסמכי העסק כדי לנסח תשובות.",
          "Google Calendar – אם בעל העסק חיבר את היומן: בדיקת זמנים פנויים ורישום תורים.",
          "Brevo – שליחת ההתראות בדוא\"ל לבעל העסק.",
          "מערכת שבעל העסק חיבר בעצמו (Webhook, למשל CRM) – פרטי הלידים והתורים נשלחים אליה לפי בחירתו.",
          "Railway – האחסון שבו פועלים השרת ומסד הנתונים.",
          "רשויות – רק אם החוק מחייב.",
        ],
      },
      {
        title: "איפה המידע נשמר",
        text: [
          "השרת ומסד הנתונים נמצאים אצל Railway, בארצות הברית. כלומר, המידע מועבר אל מחוץ לישראל, " +
            "לספקים שמחויבים לשמור עליו ולהשתמש בו רק כדי לתת את השירות.",
        ],
      },
      {
        title: "מידע שנשמר בדפדפן",
        text: [
          "Nova לא משתמשת בעוגיות פרסום או במעקב. בדפדפן נשמרים רק: פרטי הכניסה לחשבון, ערכת הצבעים והשפה, " +
            "הגדרות הנגישות, השיחה הפתוחה בצ'אט (כדי שתישאר אחרי רענון), והאם הברכה ליד כפתור הצ'אט כבר נסגרה. " +
            "האתר טוען גופנים מ-Google Fonts.",
        ],
      },
      {
        title: "כמה זמן המידע נשמר",
        text: [
          "שיחות שלא נכתבה בהן הודעה במשך 12 חודשים נמחקות אוטומטית (לידים ותורים נשארים). " +
            "שאר המידע נשמר כל עוד החשבון של העסק פעיל, או עד שבעל העסק מוחק אותו (למשל מסמך או שיחה). " +
            "אחרי סגירת חשבון המידע נמחק תוך זמן סביר, למעט מה שהחוק מחייב לשמור.",
        ],
      },
      {
        title: "אבטחת מידע",
        text: [
          "הסיסמאות נשמרות מוצפנות, מפתחות החיבורים (כמו Google Calendar) נשמרים מוצפנים, הגישה ללוח הבקרה " +
            "מוגנת בכניסה, והתקשורת מוצפנת (HTTPS). אין אבטחה מושלמת, אבל אנחנו פועלים כדי לשמור על המידע.",
        ],
      },
      {
        title: "הזכויות שלכם",
        text: [
          "לפי חוק הגנת הפרטיות, התשמ\"א-1981, אתם יכולים לבקש לעיין במידע עליכם, לתקן אותו או למחוק אותו. " +
            "לקוחות של עסק – פנו קודם לעסק; אפשר גם לכתוב לנו ונעביר את הבקשה. פניות: {email}",
        ],
      },
      {
        title: "שינויים במדיניות",
        text: ["אם נשנה את המדיניות, נעדכן את התאריך בדף הזה, ועל שינוי מהותי נודיע לבעלי העסקים בדוא\"ל."],
      },
    ],
  },
  en: {
    title: "Privacy policy",
    updatedLabel: "Last updated",
    intro: [
      "Nova gives businesses an AI assistant for their website: a chat that answers customers, collects contact details " +
        "and books appointments. This policy explains what information the service collects, why, who it is shared with, " +
        "and your rights.",
      "For the information of a business's customers (people who write in the chat on a business's site), the business is " +
        "responsible for it and Nova processes it on the business's behalf and instructions. Requests about such information " +
        "are best sent to the business first.",
    ],
    sections: [
      {
        title: "What we collect",
        list: [
          "Business owners: email, password (stored hashed with bcrypt; it cannot be read), the business details (name, services, prices, hours, logo), the text of uploaded files (the file itself is not kept, only its text), the website address that was read, the product catalog (for shops), notification settings (email), connections that were set up (Google Calendar, webhook), and the two-step sign-in key (stored encrypted).",
          "Customers of businesses who write in the chat: the messages, and, if they choose to give them, name, phone and booking details. Nova does not ask them for anything else.",
          "Technical information: the browser's time zone (to give times correctly), and the IP address recorded in server logs for security.",
        ],
      },
      {
        title: "What it is used for",
        list: [
          "To run the service: answer customers, save leads and bookings, and show them to the business owner.",
          "To notify the business owner about leads, bookings and customers who ask for a person.",
          "To keep the service secure and prevent abuse (for example, rate limits).",
          "The information is not sold and not used for advertising.",
        ],
      },
      {
        title: "Who it is shared with",
        text: ["Only with providers the service cannot work without, and only as much as needed:"],
        list: [
          "Google (Gemini): reads the messages and the business's documents to write answers.",
          "Google Calendar: if the owner connected a calendar, to check free times and add bookings.",
          "Brevo: sends the owner's email notifications.",
          "A system the owner connected (webhook, for example a CRM): leads and bookings are sent to it by the owner's choice.",
          "Railway: the hosting that runs the server and the database.",
          "Authorities: only when the law requires it.",
        ],
      },
      {
        title: "Where it is stored",
        text: [
          "The server and the database run at Railway, in the United States. So the information is transferred out of " +
            "Israel, to providers that must protect it and use it only to provide the service.",
        ],
      },
      {
        title: "What is kept in your browser",
        text: [
          "Nova uses no advertising cookies or tracking. The browser keeps only: your login, the color theme and language, " +
            "the accessibility settings, the open chat conversation (so it survives a reload), and whether the greeting next to " +
            "the chat button was closed. The site loads fonts from Google Fonts.",
        ],
      },
      {
        title: "How long it is kept",
        text: [
          "Chats with no new message for 12 months are deleted automatically (leads and bookings stay). " +
            "Other information is kept while the business's account is active, or until the owner deletes it (for example a document " +
            "or a conversation). After an account is closed, its information is deleted within a reasonable time, except what " +
            "the law requires us to keep.",
        ],
      },
      {
        title: "Security",
        text: [
          "Passwords are stored hashed, connection keys (such as Google Calendar) are stored encrypted, the dashboard requires " +
            "a login, and traffic is encrypted (HTTPS). No security is perfect, but we work to protect the information.",
        ],
      },
      {
        title: "Your rights",
        text: [
          "Under the Israeli Privacy Protection Law, 1981, you may ask to see the information about you, correct it or delete " +
            "it. Customers of a business: please contact the business first; you can also write to us and we will pass the " +
            "request on. Contact: {email}",
        ],
      },
      {
        title: "Changes",
        text: ["If we change this policy we will update the date on this page, and tell business owners by email about important changes."],
      },
    ],
  },
};

export default function Privacy() {
  return <LegalDoc docs={DOCS} updated={UPDATED} />;
}
