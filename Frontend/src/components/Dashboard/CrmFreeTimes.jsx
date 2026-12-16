import { useState } from "react";
import { usePreferences } from "../../context/PreferencesContext";
import { businessService, formatTime } from "../../services/businessService";

const EXAMPLE = `// Nova asks (POST):
{
  "event": "availability.check",
  "data": { "from": "2026-12-17T00:00", "to": "2026-12-18T00:00", "timezone": "Asia/Jerusalem" }
}

// The address answers:
{
  "busy": [
    { "start": "2026-12-17T14:00", "end": "2026-12-17T14:30" }
  ]
}`;

// "Free times from your CRM": the address Nova asks for the busy times before it books
export default function CrmFreeTimes({ state, isBusy, run }) {
  const { t } = usePreferences();
  const [url, setUrl] = useState(state.account || "");

  function save(e) {
    e.preventDefault();
    run(() => businessService.saveAvailability(url.trim()), (r) => t("integ.slots.saved", r.busy_tomorrow));
  }

  function remove() {
    if (!confirm(t("integ.slots.confirmRemove"))) return;
    run(() => businessService.deleteAvailability(), t("integ.slots.removed"));
  }

  return (
    <section className="integration">
      <div className="integration-head">
        <h3>{t("integ.slots.title")}</h3>
        <span className={`badge ${state.connected ? "on" : ""}`}>
          {state.connected ? t("integ.connected") : t("integ.notConnected")}
        </span>
      </div>
      <p className="muted">{t("integ.slots.text")}</p>
      <form className="form" onSubmit={save}>
        <label>
          {t("integ.slots.url")}
          <input type="url" dir="ltr" required maxLength={500} value={url} onChange={(e) => setUrl(e.target.value)}
                 placeholder="https://hook.eu1.make.com/…" />
        </label>
        {state.connected && (
          <label>
            {t("integ.hook.secret")}
            <input readOnly dir="ltr" value={state.secret} onFocus={(e) => e.target.select()} />
            <small>{t("integ.hook.secretHint")}</small>
          </label>
        )}
        {state.last_error && (
          <div className="error">{t("integ.lastError", formatTime(state.last_error_at))} {state.last_error}</div>
        )}
        <div className="row">
          <button className="primary" disabled={isBusy || !url.trim()}>{t("integ.slots.save")}</button>
          {state.connected && (
            <button type="button" className="link danger" disabled={isBusy} onClick={remove}>{t("integ.disconnect")}</button>
          )}
        </div>
      </form>
      <details>
        <summary>{t("integ.slots.example")}</summary>
        <pre className="code" dir="ltr">{EXAMPLE}</pre>
      </details>
    </section>
  );
}
