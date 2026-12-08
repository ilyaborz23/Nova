import { usePreferences } from "../../context/PreferencesContext";
import Footer from "../Footer/Footer";
import { CONTACT_EMAIL } from "../Footer/contact";
import "../Legal/DocPage.css";

// The accessibility statement of Nova's site (/accessibility).
// The owner of Nova must keep it true: the contact, the date and the known limitations.
const UPDATED = "2026-12-08";

const TEXT = {
  he: {
    title: "הצהרת נגישות",
    intro:
      "אנחנו ב-Nova רואים חשיבות רבה בכך שכל אדם, כולל אנשים עם מוגבלות, יוכל להשתמש באתר בקלות ובכבוד. " +
      "אנחנו פועלים להנגשת האתר בהתאם לתקנות שוויון זכויות לאנשים עם מוגבלות (התאמות נגישות לשירות), " +
      "התשע\"ג-2013, ולתקן הישראלי 5568 המבוסס על הנחיות WCAG 2.1 ברמה AA.",
    doneTitle: "מה עשינו באתר",
    done: [
      "תפריט התאמות נגישות (הכפתור הכחול בפינה): הגדלת טקסט, ניגודיות גבוהה, מצב קריאה, הדגשת קישורים, עצירת אנימציות והדגשת מיקוד.",
      "ניווט מלא במקלדת (Tab, Enter, Esc) ומסגרת מיקוד גלויה.",
      "תמיכה בעברית מימין לשמאל ובאנגלית, ובמצב בהיר וכהה.",
      "מבנה כותרות ותוויות לשדות טפסים, כדי שקוראי מסך יקראו את הדפים נכון.",
      "צבעי הטקסט בצ'אט נבחרים אוטומטית לפי הרקע, כך שהם תמיד קריאים.",
      "האתר מותאם לטלפונים ולהגדלת התצוגה בדפדפן.",
    ],
    limitsTitle: "מגבלות ידועות",
    limits: [
      "הדוגמה של הצ'אט בדף הבית היא איור להמחשה; את הצ'אט האמיתי אפשר לפתוח מהכפתור בפינת הדף.",
      "צ'אטים שעסקים מוסיפים לאתרים שלהם מוצגים בעיצוב שהעסק בחר.",
      "אנחנו ממשיכים לבדוק את האתר ולשפר אותו. אם נתקלתם בבעיה, נשמח לדעת.",
    ],
    contactTitle: "פנייה בנושא נגישות",
    contact:
      "נתקלתם בקושי בשימוש באתר, או שיש לכם הצעה לשיפור? כתבו לנו ונחזור אליכם בהקדם. " +
      "כדי שנוכל לעזור, ציינו את הדף, מה ניסיתם לעשות ובאיזה דפדפן או טכנולוגיה מסייעת השתמשתם.",
    email: "דוא\"ל",
    updated: "עדכון אחרון של ההצהרה",
  },
  en: {
    title: "Accessibility statement",
    intro:
      "At Nova we want every person, including people with disabilities, to use this site easily and with dignity. " +
      "We work to make the site accessible according to the Israeli Equal Rights for Persons with Disabilities " +
      "(Service Accessibility Adjustments) Regulations, 2013, and Israeli Standard 5568, based on WCAG 2.1 level AA.",
    doneTitle: "What we did",
    done: [
      "An accessibility menu (the blue button in the corner): bigger text, high contrast, reading mode, highlighted links, no animations and a strong focus frame.",
      "Full keyboard navigation (Tab, Enter, Esc) with a visible focus frame.",
      "Hebrew (right to left) and English, in light and dark mode.",
      "Headings and labelled form fields, so screen readers read the pages correctly.",
      "Text colors in the chat are picked from the background, so they always read well.",
      "The site works on phones and with browser zoom.",
    ],
    limitsTitle: "Known limitations",
    limits: [
      "The chat example on the home page is an illustration; the real chat opens from the button in the corner.",
      "Chats that businesses add to their own sites use the look each business chose.",
      "We keep checking and improving the site. If something doesn't work for you, please tell us.",
    ],
    contactTitle: "Accessibility contact",
    contact:
      "Had trouble using the site, or have an idea to make it better? Write to us and we'll get back to you soon. " +
      "To help us, mention the page, what you tried to do, and the browser or assistive technology you used.",
    email: "Email",
    updated: "Statement last updated",
  },
};

export default function AccessibilityStatement() {
  const { lang } = usePreferences();
  const text = TEXT[lang] || TEXT.en;

  return (
    <div className="DocPage">
      <article className="container">
        <h1>{text.title}</h1>
        <p>{text.intro}</p>

        <h2>{text.doneTitle}</h2>
        <ul>{text.done.map((item) => <li key={item}>{item}</li>)}</ul>

        <h2>{text.limitsTitle}</h2>
        <ul>{text.limits.map((item) => <li key={item}>{item}</li>)}</ul>

        <h2>{text.contactTitle}</h2>
        <p>{text.contact}</p>
        <p>{text.email}: <a href={`mailto:${CONTACT_EMAIL}`} dir="ltr">{CONTACT_EMAIL}</a></p>

        <p className="updated">{text.updated}: <time dateTime={UPDATED} dir="ltr">{UPDATED.split("-").reverse().join(".")}</time></p>
      </article>
      <Footer />
    </div>
  );
}
