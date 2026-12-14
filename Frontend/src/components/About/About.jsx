import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { usePreferences } from "../../context/PreferencesContext";
import Logo from "../Logo/Logo";
import Footer from "../Footer/Footer";
import ChatPreview from "./ChatPreview";
import Pricing from "./Pricing";
import { CalendarIcon, CrmIcon, ShopifyIcon, WixIcon, WordPressIcon } from "./PlatformIcons";
import "./About.css";

// Where "try it" buttons lead: sign-up, or the dashboard for an owner who is already logged in
function useStart() {
  const { business } = useAuth();
  const { t } = usePreferences();
  if (!business) return { isOwner: false, to: "/register", label: t("home.create") };
  return { isOwner: true, to: business.is_admin ? "/admin" : "/dashboard", label: t("home.toDashboard") };
}

// Nova's home page: what it does, what customers see, what it connects to, how to start
export default function About() {
  const { t } = usePreferences();
  const start = useStart();
  const { hash, key } = useLocation();

  // Links like /#pricing scroll to their section, also when coming from another page.
  // "Home" on the home page itself scrolls back up. The key changes on every click, even on the same address.
  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView({ behavior: "smooth" });
    else document.querySelector(".About")?.scrollTo({ top: 0, behavior: "smooth" });
  }, [hash, key]);

  return (
    <div className="About">
      <div className="container">
        <Hero />

        <section id="see">
          <h2 className="eyebrow">{t("home.seeTitle")}</h2>
          <ChatPreview />
        </section>

        <Integrations />

        <HowToStart />

        <Pricing />

        <section className="closing">
          <h2>{t("home.closing.title")}</h2>
          <p>{t("home.closing.text")}</p>
          <Link className="primary big" to={start.to}>{start.label}</Link>
        </section>
      </div>
      <Footer />
    </div>
  );
}

// The first screen: the promise, and the shortest way to try it - the business's own website address
function Hero() {
  const { t } = usePreferences();
  const { isOwner } = useStart();

  return (
    <header className="hero">
      <Logo size={64} animated className="sparkle" />
      <span className="badge"><span className="pulse" />{t("home.badge")}</span>
      <h1>
        {t("home.title1")}
        <span className="accent">{t("home.title2")}</span>
      </h1>
      <p className="lead">{t("home.lead")}</p>

      <TryForm />
      {!isOwner && <p className="fine">{t("home.fine")}</p>}

      <ul className="checks inline">
        {[1, 2, 3, 4].map((n) => <li key={n}><Check />{t(`home.point${n}`)}</li>)}
      </ul>
    </header>
  );
}

// "Connects to what you already have": only what Nova really does today
function Integrations() {
  const { t } = usePreferences();
  const start = useStart();
  const code = `<script src="${window.location.origin}/widget.js" data-business="your-business" defer></script>`;
  const tiles = [
    { icon: <WordPressIcon />, name: "WordPress", text: t("home.int.wordpress") },
    { icon: <WixIcon />, name: "Wix", text: t("home.int.wix") },
    { icon: <ShopifyIcon />, name: "Shopify", text: t("home.int.shopify") },
    { icon: <CalendarIcon />, name: "Google Calendar", text: t("home.int.calendar") },
  ];

  return (
    <section className="integrations" id="integrations">
      <div className="int-text">
        <span className="eyebrow dot">{t("home.int.eyebrow")}</span>
        <h2 className="big-title">
          {t("home.int.title1")}
          <span className="accent">{t("home.int.title2")}</span>
        </h2>
        <ul className="checks">
          {[1, 2, 3, 4].map((n) => <li key={n}><Check />{t(`home.int.point${n}`)}</li>)}
        </ul>
        <Link className="pill-button" to={start.to}>
          {start.isOwner ? start.label : t("home.int.cta")}
          <span className="arrow" aria-hidden="true">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4"
                 strokeLinecap="round" strokeLinejoin="round"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
          </span>
        </Link>
      </div>

      <div className="int-panel">
        {tiles.map((tile) => (
          <div className="tile" key={tile.name}>
            <span className="tile-icon">{tile.icon}</span>
            <strong>{tile.name}</strong>
            <small>{tile.text}</small>
          </div>
        ))}
        <div className="tile wide">
          <span className="tile-icon"><CrmIcon /></span>
          <div>
            <strong>{t("home.int.crm")}</strong>
            <small>{t("home.int.crmText")}</small>
          </div>
          <div className="chips" dir="ltr">
            {["Monday", "HubSpot", "Salesforce", "Make", "Zapier"].map((name) => <span key={name}>{name}</span>)}
          </div>
        </div>
        <div className="tile wide code-tile">
          <div className="code-head">
            <strong>{t("home.int.any")}</strong>
            <small>{t("home.int.anyText")}</small>
          </div>
          <code dir="ltr">{code}</code>
        </div>
      </div>
    </section>
  );
}

// "Your website address" + button: sign-up starts with the address already filled in
function TryForm({ className = "" }) {
  const { t } = usePreferences();
  const navigate = useNavigate();
  const [url, setUrl] = useState("");
  const start = useStart();

  function submit(e) {
    e.preventDefault();
    const address = url.trim();
    navigate(address ? `/register?url=${encodeURIComponent(address)}` : "/register");
  }

  // Already an owner: nothing to sign up for, just the way to the dashboard
  if (start.isOwner) {
    return <Link className={`primary big to-dashboard ${className}`} to={start.to}>{start.label}</Link>;
  }

  return (
    <form className={`try ${className}`} onSubmit={submit}>
      <input dir={url ? "ltr" : undefined} value={url} onChange={(e) => setUrl(e.target.value)} maxLength={500}
             placeholder={t("home.urlPh")} aria-label={t("home.urlLabel")} inputMode="url"
             spellCheck={false} autoComplete="url" autoCapitalize="none" />
      <button className="primary">{t("home.try")}</button>
    </form>
  );
}

// "From a website address to an assistant that answers": the three steps of the sign-up, each with a small picture
function HowToStart() {
  const { t } = usePreferences();
  const pictures = [<AddressPicture key={1} />, <LearningPicture key={2} />, <ChatPicture key={3} />];

  return (
    <section className="how" id="how">
      <span className="eyebrow dot">{t("home.howTitle")}</span>
      <h2 className="big-title">
        {t("home.how.title1")}
        <span className="accent">{t("home.how.title2")}</span>
      </h2>

      <ol className="timeline">
        {[1, 2, 3].map((n, i) => (
          <li key={n}>
            <div className="tl-head">
              <span className="number">{n}</span>
              <span className="time">{t(`home.step${n}.time`)}</span>
              {i < 2 && <span className="tl-line" aria-hidden="true" />}
            </div>
            <h3>{t(`home.step${n}.title`)}</h3>
            <p>{t(`home.step${n}.text`)}</p>
            <div className="tl-picture" aria-hidden="true">{pictures[i]}</div>
          </li>
        ))}
      </ol>

      <div className="start-bar">
        <strong>{t("home.startHere")}</strong>
        <TryForm className="flat" />
      </div>
    </section>
  );
}

function AddressPicture() {
  const { t } = usePreferences();
  return (
    <div className="pic-address">
      <div className="pic-field" dir="ltr">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2"
             strokeLinecap="round"><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1" /><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1" /></svg>
        <span>yoursite.co.il</span><i className="caret" />
      </div>
      <span className="pic-button">{t("home.try")}</span>
    </div>
  );
}

function LearningPicture() {
  const { t } = usePreferences();
  return (
    <div className="pic-learning">
      <div className="pic-row"><strong>{t("home.pic.learning")}</strong><span dir="ltr">82%</span></div>
      <div className="pic-bar"><span /></div>
      <ul>
        <li className="done"><Check />{t("home.pic.services")}</li>
        <li className="done"><Check />{t("home.pic.hours")}</li>
        <li><span className="pending" />{t("home.pic.faq")}</li>
      </ul>
    </div>
  );
}

function ChatPicture() {
  const { t } = usePreferences();
  return (
    <div className="pic-chat">
      <div className="pic-chat-head"><span className="pic-logo"><Logo size={16} /></span>{t("home.pic.chatName")}</div>
      <div className="pic-chat-body"><p>{t("home.pic.chatHello")}</p></div>
    </div>
  );
}

function Check() {
  return (
    <span className="check" aria-hidden="true">
      <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3.2"
           strokeLinecap="round" strokeLinejoin="round"><path d="m5 12 5 5 9-10" /></svg>
    </span>
  );
}
