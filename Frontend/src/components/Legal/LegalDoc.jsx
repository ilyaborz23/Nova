import { usePreferences } from "../../context/PreferencesContext";
import Footer from "../Footer/Footer";
import { CONTACT_EMAIL } from "../Footer/contact";
import "./DocPage.css";

// A legal text page (privacy policy, terms of use) in the visitor's language.
// `docs` = { he: {...}, en: {...} }: title, intro, sections [{ title, text: [...], list: [...] }].
// {email} in a text becomes the contact address.
export default function LegalDoc({ docs, updated }) {
  const { lang } = usePreferences();
  const doc = docs[lang] || docs.en;
  const fill = (line) => line.replaceAll("{email}", CONTACT_EMAIL);

  return (
    <div className="DocPage">
      <article className="container">
        <h1>{doc.title}</h1>
        {doc.intro.map((line) => <p key={line}>{fill(line)}</p>)}
        {doc.sections.map((section) => (
          <section key={section.title}>
            <h2>{section.title}</h2>
            {(section.text || []).map((line) => <p key={line}>{fill(line)}</p>)}
            {section.list && <ul>{section.list.map((item) => <li key={item}>{fill(item)}</li>)}</ul>}
          </section>
        ))}
        <p className="updated">
          {doc.updatedLabel}: <time dateTime={updated} dir="ltr">{updated.split("-").reverse().join(".")}</time>
        </p>
      </article>
      <Footer />
    </div>
  );
}
