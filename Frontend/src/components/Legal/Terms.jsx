import { LEGAL_NAME } from "../Footer/contact";
import LegalDoc from "./LegalDoc";

// Terms of use (/terms). A DRAFT: have a lawyer check it before launch.
const UPDATED = "2026-12-16";

const DOCS = {
  he: {
    title: "תנאי שימוש",
    updatedLabel: "עדכון אחרון",
    intro: [
      "התנאים האלה חלים על השימוש באתר Nova ובשירות: עוזר AI שעסקים מוסיפים לאתר שלהם. " +
        "הרשמה לשירות או שימוש בו הם הסכמה לתנאים האלה ולמדיניות הפרטיות.",
    ],
    sections: [
      {
        title: "השירות",
        text: [
          `השירות Nova (Novachat Israel) מופעל על ידי ${LEGAL_NAME}, עוסק פטור.`,
          "Nova לומדת את העסק מהאתר שלו ומהמידע שבעל העסק מוסיף, עונה ללקוחות בצ'אט, אוספת לידים ורושמת בקשות לתורים. " +
            "השירות ניתן כרגע ללא תשלום. אם יתווספו תשלומים, נודיע על כך מראש ולא נחייב בלי הסכמה.",
        ],
      },
      {
        title: "החשבון שלכם",
        list: [
          "פרטי ההרשמה צריכים להיות נכונים, ואתם אחראים לשמור על הסיסמה.",
          "חשבון אחד מתאים לעסק אחד. אתם אחראים לכל פעולה שנעשית בחשבון.",
        ],
      },
      {
        title: "האחריות של בעל העסק",
        list: [
          "המידע שהעוזר משתמש בו (שירותים, מחירים, שעות, מסמכים) הוא באחריותכם. בדקו שהוא נכון ועדכני.",
          "אתם אחראים לפעול לפי החוק מול הלקוחות שלכם, כולל הודעה על פרטיות באתר שלכם ושימוש בפרטים שנאספו רק לצורך הפנייה.",
          "אין להעלות תוכן שאינו שלכם או שאין לכם זכות להשתמש בו, ואין להשתמש בשירות לדואר זבל, להטעיה או לכל מטרה לא חוקית.",
        ],
      },
      {
        title: "תשובות של בינה מלאכותית",
        text: [
          "העוזר מנסח תשובות בעזרת בינה מלאכותית, על בסיס המידע של העסק. הוא מונחה לא להמציא מחירים או התחייבויות, " +
            "אבל הוא עלול לטעות. תורים שנקבעים בצ'אט מאושרים מיד, ובעל העסק מקבל הודעה ויכול לבטל אותם בלוח הבקרה. " +
            "בדקו את השיחות מדי פעם ועדכנו את המידע לפי הצורך.",
        ],
      },
      {
        title: "זמינות ואחריות",
        text: [
          "אנחנו פועלים כדי שהשירות יהיה זמין ותקין, אבל הוא ניתן כמו שהוא (AS IS), ויכולות להיות תקלות או הפסקות. " +
            "ככל שהחוק מתיר, Nova לא תהיה אחראית לנזק עקיף, לאובדן הכנסה או לתוצאה של תשובה שגויה של העוזר.",
        ],
      },
      {
        title: "קניין רוחני",
        text: [
          "התוכנה, העיצוב והמותג של Nova שייכים ל-Nova. המידע והתוכן של העסק נשארים של העסק, " +
            "ואתם מרשים ל-Nova להשתמש בהם רק כדי להפעיל עבורכם את השירות.",
        ],
      },
      {
        title: "הפסקת שימוש",
        text: [
          "אפשר להפסיק להשתמש בשירות בכל עת ולבקש למחוק את החשבון: {email}. " +
            "אנחנו רשאים להשעות חשבון שמפר את התנאים או משתמש בשירות לרעה.",
        ],
      },
      {
        title: "שינויים, דין ופנייה",
        text: [
          "אם נשנה את התנאים, נעדכן את התאריך בדף הזה, ועל שינוי מהותי נודיע בדוא\"ל. " +
            "על התנאים חל הדין הישראלי, וסמכות השיפוט לבתי המשפט המוסמכים בישראל. שאלות: {email}",
        ],
      },
    ],
  },
  en: {
    title: "Terms of use",
    updatedLabel: "Last updated",
    intro: [
      "These terms apply to the Nova website and service: an AI assistant that businesses add to their website. " +
        "Signing up or using the service means you agree to these terms and to the privacy policy.",
    ],
    sections: [
      {
        title: "The service",
        text: [
          `Nova (Novachat Israel) is run by ${LEGAL_NAME}, a registered sole proprietor in Israel.`,
          "Nova learns a business from its website and from what the owner adds, answers customers in the chat, collects leads " +
            "and books appointments. The service is currently free. If fees are added, we will announce them in advance " +
            "and won't charge without your consent.",
        ],
      },
      {
        title: "Your account",
        list: [
          "Your sign-up details must be correct, and you are responsible for keeping your password safe.",
          "One account is for one business. You are responsible for everything done in your account.",
        ],
      },
      {
        title: "The business owner's responsibility",
        list: [
          "The information the assistant uses (services, prices, hours, documents) is your responsibility. Keep it correct and up to date.",
          "You are responsible for following the law toward your customers, including a privacy notice on your site and using the details collected only to reply to them.",
          "Do not upload content that is not yours or that you have no right to use, and do not use the service for spam, deception or anything unlawful.",
        ],
      },
      {
        title: "AI answers",
        text: [
          "The assistant writes answers with artificial intelligence, based on the business's information. It is instructed not to " +
            "invent prices or promises, but it can make mistakes. Bookings made in the chat are confirmed at once; the owner is notified and can cancel them in the " +
            "dashboard. Check the conversations from time to time and update your information as needed.",
        ],
      },
      {
        title: "Availability and liability",
        text: [
          "We work to keep the service available and working, but it is provided as is, and there can be faults or interruptions. " +
            "To the extent the law allows, Nova is not liable for indirect damage, lost income, or the result of a wrong answer by the assistant.",
        ],
      },
      {
        title: "Intellectual property",
        text: [
          "Nova's software, design and brand belong to Nova. The business's information and content remain the business's, " +
            "and you allow Nova to use them only to run the service for you.",
        ],
      },
      {
        title: "Stopping",
        text: [
          "You can stop using the service at any time and ask to delete your account: {email}. " +
            "We may suspend an account that breaks these terms or misuses the service.",
        ],
      },
      {
        title: "Changes, law and contact",
        text: [
          "If we change these terms we will update the date on this page, and tell you by email about important changes. " +
            "These terms are governed by Israeli law, and the competent courts in Israel have jurisdiction. Questions: {email}",
        ],
      },
    ],
  },
};

export default function Terms() {
  return <LegalDoc docs={DOCS} updated={UPDATED} />;
}
