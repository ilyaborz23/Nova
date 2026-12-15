import { createContext, useContext, useEffect, useState } from "react";
import { flushSync } from "react-dom";
import { strings } from "../i18n/strings";

const PreferencesContext = createContext(null);

function saved(key) {
  try { return localStorage.getItem(key); } catch { return null; }
}

function save(key, value) {
  try { localStorage.setItem(key, value); } catch { /* private mode: only for this visit */ }
}

// Hebrew, unless the visitor chose English. A business's chat has its own language (widgetStrings):
// there the page stays left to right as long as nothing was chosen. The same rule is in index.html.
function firstLang() {
  const lang = saved("nova-lang");
  if (lang === "he" || lang === "en") return lang;
  return globalThis.location?.pathname.startsWith("/chat/") ? "en" : "he";
}

// The site's theme (light / dark) and language (Hebrew by default / English), chosen in the menu.
// index.html applies them before React starts, so the page does not flash.
// Cross-fade from the old page to the new one (where the browser can, and motion is welcome)
function smoothly(change) {
  const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  if (!document.startViewTransition || reduced) return change();
  document.startViewTransition(() => flushSync(change));
}

export function PreferencesProvider({ children }) {
  const [theme, setThemeState] = useState(() => document.documentElement.dataset.theme || "light");
  const [lang, setLangState] = useState(firstLang);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "he" ? "rtl" : "ltr";
  }, [lang]);

  // No saved choice yet: follow the system when it changes
  useEffect(() => {
    if (saved("nova-theme")) return;
    const media = window.matchMedia?.("(prefers-color-scheme: dark)");
    const follow = (e) => setThemeState(e.matches ? "dark" : "light");
    media?.addEventListener("change", follow);
    return () => media?.removeEventListener("change", follow);
  }, []);

  function toggleTheme() {
    const next = theme === "dark" ? "light" : "dark";
    save("nova-theme", next);
    smoothly(() => {
      setThemeState(next);
      document.documentElement.dataset.theme = next;
    });
  }

  function setLang(next) {
    if (next === lang) return;
    save("nova-lang", next);
    smoothly(() => {
      setLangState(next);
      document.documentElement.lang = next;
      document.documentElement.dir = next === "he" ? "rtl" : "ltr";
    });
  }

  // t("menu.home") -> the text in the current language; a function entry takes arguments
  function t(key, ...args) {
    const entry = strings[lang][key] ?? strings.en[key] ?? key;
    return typeof entry === "function" ? entry(...args) : entry;
  }

  return (
    <PreferencesContext.Provider value={{ theme, toggleTheme, lang, setLang, t, dir: lang === "he" ? "rtl" : "ltr" }}>
      {children}
    </PreferencesContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function usePreferences() {
  return useContext(PreferencesContext);
}
