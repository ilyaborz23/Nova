import { useEffect, useState } from "react";
import { usePreferences } from "../../context/PreferencesContext";
import { DefaultBotIcon } from "../ChatArea/BotAvatar";

const reducedMotion = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

// An example chat, played message by message: what customers see on a business's site
export default function ChatPreview() {
  const { t, lang } = usePreferences();
  const conversation = t("preview.conversation");
  const features = t("preview.features");
  // How many messages are shown. While the next one is the bot's, it is "typing".
  const [shown, setShown] = useState(() => (reducedMotion() ? 99 : 1));
  const done = shown >= conversation.length;
  const [playedLang, setPlayedLang] = useState(lang);
  // A new language starts the example chat over
  if (playedLang !== lang) {
    setPlayedLang(lang);
    setShown(reducedMotion() ? 99 : 1);
  }
  const typing = !done && conversation[shown].from === "bot";

  useEffect(() => {
    if (reducedMotion()) return;
    // The bot types for a moment; the customer's next message comes a bit later; then the chat starts over
    const delay = done ? 6000 : typing ? 1500 : 1700;
    const timer = setTimeout(() => setShown((n) => (n >= conversation.length ? 1 : n + 1)), delay);
    return () => clearTimeout(timer);
  }, [shown, done, typing, conversation.length]);

  return (
    <div className="chat-preview">
      <div className="site-wrap">
      <div className="site" aria-label={t("preview.siteLabel")}>
        <div className="site-bar">
          <span /><span /><span />
          <div className="address">bella-hair.co.il</div>
        </div>
        <div className="site-page" aria-hidden="true">
          <div className="site-nav">
            <span className="site-logo" />
            <b>{t("preview.site")}</b>
            <i /><i /><i />
          </div>
          <div className="site-hero">
            <div className="site-hero-text">
              <div className="site-heading">{t("preview.heading")[0]}<br />{t("preview.heading")[1]}</div>
              <div className="line w80" />
              <div className="line w60" />
              <span className="site-button">{t("preview.book")}</span>
            </div>
          </div>
          <div className="site-cards">
            <div><span className="pic pic1" /><i /></div>
            <div><span className="pic pic2" /><i /></div>
            <div><span className="pic pic3" /><i /></div>
          </div>
        </div>

        <div className="widget" role="img" aria-label={t("preview.chatLabel")}>
          <div className="widget-header">
            <span className="widget-avatar"><DefaultBotIcon size={28} /></span>
            <div>
              <strong>{t("preview.bot")}</strong>
              <small><span className="dot" />{t("preview.site")}</small>
            </div>
          </div>
          <div className="widget-messages">
            {conversation.slice(0, shown).map((m, i) => (
              <div key={i} className={`bubble ${m.from}`}>{m.text}</div>
            ))}
            {typing && <div className="bubble bot typing"><span /><span /><span /></div>}
          </div>
          <div className="widget-input">
            <span>{t("preview.placeholder")}</span>
            <span className="send" />
          </div>
        </div>
        <div className="launcher" aria-hidden="true">✕</div>
      </div>
      </div>

      <ul className="preview-features">
        {features.map((f) => (
          <li key={f.title}>
            <span className="feature-icon">{f.icon}</span>
            <div>
              <h3>{f.title}</h3>
              <p>{f.text}</p>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
