import { useEffect, useState } from "react";
import { usePreferences } from "../../context/PreferencesContext";
import { DefaultBotIcon } from "../ChatArea/BotAvatar";

const reducedMotion = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

// Two example chats on two example sites, played message by message and in turn:
// a salon (the bot checks free times and books) and a store (questions with buttons, product cards, the cart).
// A step is { from: "user" | "bot", text, choices?, products? } or { from: "cart", product } (the customer taps
// "Add to cart" on a card).
export default function ChatPreview() {
  const { t, lang } = usePreferences();
  const scenes = t("preview.scenes");
  const features = t("preview.features");
  const [scene, setScene] = useState(0);
  const steps = scenes[scene].steps;
  // How many steps are shown. While the next one is the bot's, it is "typing".
  const [shown, setShown] = useState(() => (reducedMotion() ? 99 : 1));
  const done = shown >= steps.length;
  const [playedLang, setPlayedLang] = useState(lang);
  // A new language starts the example over
  if (playedLang !== lang) {
    setPlayedLang(lang);
    setScene(0);
    setShown(reducedMotion() ? 99 : 1);
  }
  const typing = !done && steps[shown].from === "bot";

  function show(index) {
    setScene(index);
    setShown(reducedMotion() ? 99 : 1);
  }

  useEffect(() => {
    if (reducedMotion()) return;
    // The bot types for a moment; the customer's next step comes a bit later; then the other example starts
    const delay = done ? 6000 : typing ? 1500 : 1700;
    const timer = setTimeout(() => {
      if (done) show((scene + 1) % scenes.length);
      else setShown((n) => n + 1);
    }, delay);
    return () => clearTimeout(timer);
  }, [shown, done, typing, scene, scenes.length]);

  const s = scenes[scene];
  const visible = steps.slice(0, shown);
  const added = new Set(visible.filter((m) => m.from === "cart").map((m) => m.product));

  return (
    <div className="chat-preview">
      <div className="site-wrap">
        <div className="preview-tabs" role="tablist">
          {scenes.map((sc, i) => (
            <button key={sc.tab} type="button" role="tab" aria-selected={i === scene}
                    className={i === scene ? "on" : ""} onClick={() => show(i)}>
              {sc.tab}
            </button>
          ))}
        </div>
        <div className={`site ${s.key}`} aria-label={s.siteLabel}>
          <div className="site-bar">
            <span /><span /><span />
            <div className="address">{s.domain}</div>
          </div>
          <div className="site-page" aria-hidden="true">
            <div className="site-nav">
              <span className="site-logo" />
              <b>{s.site}</b>
              <i /><i /><i />
            </div>
            <div className="site-hero">
              <div className="site-hero-text">
                <div className="site-heading">{s.heading[0]}<br />{s.heading[1]}</div>
                <div className="line w80" />
                <div className="line w60" />
                <span className="site-button">{s.button}</span>
              </div>
            </div>
            <div className="site-cards">
              <div><span className="pic pic1" /><i /></div>
              <div><span className="pic pic2" /><i /></div>
              <div><span className="pic pic3" /><i /></div>
            </div>
          </div>

          <div className="widget" role="img" aria-label={s.chatLabel}>
            <div className="widget-header">
              <span className="widget-avatar"><DefaultBotIcon size={28} /></span>
              <div>
                <strong>{s.bot}</strong>
                <small><span className="dot" />{s.site}</small>
              </div>
            </div>
            <div className="widget-messages" key={`${scene}-${lang}`}>
              {visible.map((m, i) => {
                if (m.from === "cart") return null;
                // The answer the customer tapped: the next step, once it is shown
                const next = visible[i + 1];
                const chosen = m.choices && next?.from === "user" ? next.text : null;
                return (
                  <div key={i} className={`step ${m.from}`}>
                    {m.text && <div className={`bubble ${m.from}`}>{m.text}</div>}
                    {m.choices && (
                      <div className="preview-choices">
                        {m.choices.map((c) => (
                          <span key={c} className={chosen === c ? "chosen" : chosen ? "faded" : ""}>{c}</span>
                        ))}
                      </div>
                    )}
                    {m.products && (
                      <div className="preview-products">
                        {m.products.map((p, j) => (
                          <div key={p.name} className={`preview-product ${p.pick ? "pick" : ""}`}>
                            <span className={`product-pic pic${j + 1}`}>👟</span>
                            {p.pick && <em>{s.pick}</em>}
                            <b>{p.name}</b>
                            <span className="product-price">{p.price}{p.old && <s>{p.old}</s>}</span>
                            <span className={`product-add ${added.has(j) ? "added" : ""}`}>
                              {added.has(j) ? s.added : s.add}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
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
