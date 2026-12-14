import { useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { usePreferences } from "../../context/PreferencesContext";
import WidgetAppearance from "./WidgetAppearance";

export default function Widget() {
  const { business } = useAuth();
  const { t } = usePreferences();
  const [copied, setCopied] = useState("");
  const origin = window.location.origin;
  const chatUrl = `${origin}/chat/${business.slug}`;
  const snippet = `<script src="${origin}/widget.js" data-business="${business.slug}" defer></script>`;

  async function copy(text, what) {
    await navigator.clipboard.writeText(text);
    setCopied(what);
    setTimeout(() => setCopied(""), 2000);
  }

  return (
    <>
      <h1>{t("widget.title")}</h1>
      {/* The social plan answers in WhatsApp / Instagram / Messenger only: the button does not show on a site */}
      {business.features?.site_chat === false && <div className="card plan-note">{t("plan.siteChatOnly")}</div>}

      <WidgetAppearance />

      <div className="card">
        <h2>{t("widget.buttonTitle")}</h2>
        <p className="muted">
          {t("widget.buttonText1")} <code dir="ltr">&lt;/body&gt;</code> {t("widget.buttonText2")}
        </p>
        <pre className="code" dir="ltr">{snippet}</pre>
        <button className="secondary" onClick={() => copy(snippet, "snippet")}>
          {copied === "snippet" ? t("dash.copied") : t("widget.copyCode")}
        </button>
      </div>

      <div className="card">
        <h2>{t("widget.linkTitle")}</h2>
        <p className="muted">{t("widget.linkText")}</p>
        <pre className="code" dir="ltr">{chatUrl}</pre>
        <div className="row">
          <button className="secondary" onClick={() => copy(chatUrl, "link")}>
            {copied === "link" ? t("dash.copied") : t("widget.copyLink")}
          </button>
          <a className="secondary" href={chatUrl} target="_blank" rel="noreferrer">{t("widget.open")}</a>
        </div>
        <p className="muted small">{t("widget.changeAddress", business.slug)}</p>
      </div>
    </>
  );
}
