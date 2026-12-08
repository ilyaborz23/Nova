import { useEffect, useId, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { usePreferences } from "../../context/PreferencesContext";
import { OPEN_EVENT } from "./openMenu";
import "./AccessibilityMenu.css";

// Accessibility adjustments for Nova's site (not the businesses' chat): text size, high contrast,
// reading mode, highlighted links, no animations, a strong focus frame. Kept in the browser.
// index.html applies the saved choice before the first paint; this menu changes it.
const STORAGE_KEY = "nova-a11y";
const MAX_TEXT = 3;
const TOGGLES = [
  { key: "contrast", icon: <path d="M12 3a9 9 0 1 0 0 18zM12 3a9 9 0 0 1 0 18" /> },
  { key: "readable", icon: <path d="M4 6h16M4 10h16M4 14h10M4 18h12" /> },
  { key: "links", icon: <><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1" /><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1" /></> },
  { key: "still", icon: <rect x="7" y="7" width="10" height="10" rx="1.5" /> },
  { key: "focus", icon: <><path d="M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3" /><circle cx="12" cy="12" r="2.5" /></> },
];
const EMPTY = { text: 0, contrast: false, readable: false, links: false, still: false, focus: false };

function load() {
  try {
    return { ...EMPTY, ...JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}") };
  } catch {
    return { ...EMPTY };
  }
}

// The settings live on <html>, so they reach every page and every component
function apply(settings) {
  const root = document.documentElement;
  if (settings.text > 0) root.dataset.a11yText = String(settings.text);
  else delete root.dataset.a11yText;
  for (const { key } of TOGGLES) root.classList.toggle(`a11y-${key}`, settings[key] === true);
}

export default function AccessibilityMenu() {
  const { t } = usePreferences();
  const [isOpen, setIsOpen] = useState(false);
  const [settings, setSettings] = useState(load);
  const buttonRef = useRef(null);
  const panelRef = useRef(null);
  const titleId = useId();

  useEffect(() => {
    apply(settings);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
    } catch { /* settings stay for this visit */ }
  }, [settings]);

  useEffect(() => {
    const open = () => setIsOpen(true);
    window.addEventListener(OPEN_EVENT, open);
    return () => window.removeEventListener(OPEN_EVENT, open);
  }, []);

  // Esc or a click outside closes the panel; focus goes into it on open
  useEffect(() => {
    if (!isOpen) return undefined;
    panelRef.current?.querySelector("button")?.focus();
    function onKey(e) {
      if (e.key === "Escape") {
        setIsOpen(false);
        buttonRef.current?.focus();
      }
    }
    function onClick(e) {
      if (!panelRef.current?.contains(e.target) && !buttonRef.current?.contains(e.target)) setIsOpen(false);
    }
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onClick);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onClick);
    };
  }, [isOpen]);

  const change = (values) => setSettings((prev) => ({ ...prev, ...values }));
  const isChanged = JSON.stringify(settings) !== JSON.stringify(EMPTY);

  return (
    <div className="AccessibilityMenu">
      {isOpen && (
        <div className="a11y-panel" ref={panelRef} role="dialog" aria-labelledby={titleId}>
          <div className="a11y-head">
            <h2 id={titleId}>{t("a11y.title")}</h2>
            <button type="button" className="a11y-close" onClick={() => setIsOpen(false)} aria-label={t("a11y.close")}>
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2"
                   strokeLinecap="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12" /></svg>
            </button>
          </div>

          <div className="a11y-body">
            <span className="a11y-label">{t("a11y.textSize")}</span>
            <div className="a11y-text-row">
              <button type="button" className="a11y-option grow" disabled={settings.text >= MAX_TEXT}
                      onClick={() => change({ text: settings.text + 1 })}>
                <span aria-hidden="true">+</span> {t("a11y.bigger")}
              </button>
              <button type="button" className="a11y-option" disabled={settings.text === 0}
                      onClick={() => change({ text: 0 })}>{t("a11y.reset")}</button>
            </div>
            <small className="a11y-level" aria-live="polite">{t("a11y.level")}: {t(`a11y.level${settings.text}`)}</small>

            {TOGGLES.map(({ key, icon }) => (
              <button key={key} type="button" className={`a11y-option toggle ${settings[key] ? "on" : ""}`}
                      aria-pressed={settings[key]} onClick={() => change({ [key]: !settings[key] })}>
                <span className="a11y-icon">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
                       strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{icon}</svg>
                </span>
                {t(`a11y.${key}`)}
                {settings[key] && <span className="a11y-on" aria-hidden="true">✓</span>}
              </button>
            ))}

            <button type="button" className="a11y-reset-all" disabled={!isChanged} onClick={() => setSettings({ ...EMPTY })}>
              {t("a11y.resetAll")}
            </button>
          </div>

          <p className="a11y-foot">
            {t("a11y.trouble")} <Link to="/accessibility" onClick={() => setIsOpen(false)}>{t("a11y.statement")}</Link>.
          </p>
        </div>
      )}

      <button type="button" ref={buttonRef} className="a11y-button" onClick={() => setIsOpen(!isOpen)}
              aria-expanded={isOpen} aria-label={t("a11y.open")} title={t("a11y.open")}>
        <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
             strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <circle cx="12" cy="4.5" r="1.8" fill="currentColor" stroke="none" />
          <path d="M5 8.5c2.3.7 4.6 1 7 1s4.7-.3 7-1" />
          <path d="M12 9.5v5M12 14.5l-3 6M12 14.5l3 6" />
        </svg>
      </button>
    </div>
  );
}
