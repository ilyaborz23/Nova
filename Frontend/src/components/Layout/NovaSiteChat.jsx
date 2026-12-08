import { useEffect } from "react";
import { useLocation } from "react-router-dom";
import { usePreferences } from "../../context/PreferencesContext";

// Nova's own assistant on Nova's home page: the same widget businesses put on their sites,
// so visitors see what they get. On when VITE_NOVA_CHAT_SLUG (the chat address of the "Nova" business) is set.
const SLUG = import.meta.env.VITE_NOVA_CHAT_SLUG;

export default function NovaSiteChat() {
  const { pathname } = useLocation();
  const { theme } = usePreferences(); // the chat takes the site's light / dark style
  const isOn = Boolean(SLUG) && pathname === "/";

  useEffect(() => {
    if (!isOn) return;
    const script = document.createElement("script");
    script.src = `${window.location.origin}/widget.js`;
    script.dataset.business = SLUG;
    script.dataset.theme = theme;
    script.defer = true;
    document.body.appendChild(script);
    // Leaving the home page (e.g. to sign up) or switching the site's theme: take the widget away
    // (with a new theme it is added again; the conversation itself is kept by the chat)
    return () => {
      script.remove();
      document.getElementById("nova-widget-style")?.remove();
      document.getElementById("nova-launcher")?.remove();
      document.getElementById("nova-frame")?.remove();
      document.getElementById("nova-teaser")?.remove();
    };
  }, [isOn, theme]);

  return null;
}
