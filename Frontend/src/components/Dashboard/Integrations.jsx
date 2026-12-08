import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { usePreferences } from "../../context/PreferencesContext";
import { getErrorMessage } from "../../services/api";
import { businessService, formatDate } from "../../services/businessService";

const WEBHOOK_EXAMPLE = `{
  "event": "booking.created",
  "sent_at": "2026-12-08T10:15:00+00:00",
  "business": { "id": 1, "slug": "bella", "name": "Bella" },
  "data": {
    "booking_id": 42, "name": "Dan Cohen", "phone": "052-1234567",
    "service": "Men's haircut", "starts_at": "2026-12-09T17:00",
    "duration_minutes": 30, "note": null
  },
  "conversation_url": "https://…/dashboard/conversations?open=…"
}`;

// Connections to the owner's other systems: Google Calendar (free times + events) and a webhook (any CRM)
export default function Integrations() {
  const { t } = usePreferences();
  const [searchParams, setSearchParams] = useSearchParams();
  const [data, setData] = useState(null);
  const [url, setUrl] = useState("");
  // Back from Google's page: ?google=connected | cancelled | error&detail=...
  const [message, setMessage] = useState(() => {
    const google = searchParams.get("google");
    if (!google) return null;
    const detail = searchParams.get("detail");
    return { ok: google === "connected", text: t(`integ.google.${google}`) + (detail ? ` ${detail}` : "") };
  });
  const [isBusy, setIsBusy] = useState(false);
  const [copied, setCopied] = useState(false);

  function load() {
    return businessService.getIntegrations().then((d) => {
      setData(d);
      setUrl(d.webhook.account || "");
    });
  }

  useEffect(() => {
    load().catch((err) => setMessage({ ok: false, text: getErrorMessage(err) }));
    if (searchParams.get("google")) setSearchParams({}, { replace: true }); // a reload must not show it again
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function run(action, successText) {
    setIsBusy(true);
    setMessage(null);
    try {
      await action();
      await load();
      if (successText) setMessage({ ok: true, text: successText });
    } catch (err) {
      setMessage({ ok: false, text: getErrorMessage(err) });
      load().catch(() => {});
    } finally {
      setIsBusy(false);
    }
  }

  async function connectGoogle() {
    setIsBusy(true);
    setMessage(null);
    try {
      window.location.href = await businessService.startGoogleCalendar(); // Google's page, then back here
    } catch (err) {
      setMessage({ ok: false, text: getErrorMessage(err) });
      setIsBusy(false);
    }
  }

  function disconnectGoogle() {
    if (!confirm(t("integ.google.confirmDisconnect"))) return;
    run(() => businessService.disconnectGoogleCalendar(), t("integ.google.disconnected"));
  }

  function saveWebhook(e) {
    e.preventDefault();
    run(() => businessService.saveWebhook(url.trim()), t("integ.hook.saved"));
  }

  function removeWebhook() {
    if (!confirm(t("integ.hook.confirmRemove"))) return;
    run(() => businessService.deleteWebhook(), t("integ.hook.removed"));
  }

  async function copySecret() {
    await navigator.clipboard.writeText(data.webhook.secret);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  if (!data) {
    return (
      <>
        <h1>{t("integ.title")}</h1>
        {message ? <div className="error">{message.text}</div> : <p className="muted">{t("dash.loading")}</p>}
      </>
    );
  }

  const google = data.google_calendar;
  const hook = data.webhook;

  return (
    <>
      <h1>{t("integ.title")}</h1>
      <p className="muted">{t("integ.intro")}</p>
      {message && <div className={message.ok ? "success" : "error"}>{message.text}</div>}

      <div className="card integration">
        <div className="integration-head">
          <h2>Google Calendar</h2>
          <span className={`badge ${google.connected ? "on" : ""}`}>
            {google.connected ? t("integ.connected") : t("integ.notConnected")}
          </span>
        </div>
        <p className="muted">{t("integ.google.text")}</p>

        {!google.available ? (
          <p className="muted"><small>{t("integ.serverOff")}</small></p>
        ) : google.connected ? (
          <>
            <p>{t("integ.google.account")} <strong dir="ltr">{google.account}</strong></p>
            {google.last_error && (
              <div className="error">{t("integ.lastError", formatDate(google.last_error_at))} {google.last_error}</div>
            )}
            <div className="row">
              <button className="secondary" disabled={isBusy} onClick={connectGoogle}>{t("integ.google.reconnect")}</button>
              <button className="link danger" disabled={isBusy} onClick={disconnectGoogle}>{t("integ.disconnect")}</button>
            </div>
          </>
        ) : (
          <button className="primary" disabled={isBusy} onClick={connectGoogle}>{t("integ.google.connect")}</button>
        )}
      </div>

      <div className="card integration">
        <div className="integration-head">
          <h2>{t("integ.hook.title")}</h2>
          <span className={`badge ${hook.connected ? "on" : ""}`}>
            {hook.connected ? t("integ.connected") : t("integ.notConnected")}
          </span>
        </div>
        <p className="muted">{t("integ.hook.text")}</p>

        <form className="form" onSubmit={saveWebhook}>
          <label>
            {t("integ.hook.url")}
            <input type="url" dir="ltr" required maxLength={500} value={url} onChange={(e) => setUrl(e.target.value)}
                   placeholder="https://hook.eu1.make.com/…" />
            <small>{t("integ.hook.urlHint")}</small>
          </label>

          {hook.connected && (
            <label>
              {t("integ.hook.secret")}
              <div className="row">
                <input readOnly dir="ltr" value={hook.secret} onFocus={(e) => e.target.select()} />
                <button type="button" className="secondary" onClick={copySecret}>
                  {copied ? t("dash.copied") : t("integ.copy")}
                </button>
              </div>
              <small>{t("integ.hook.secretHint")}</small>
            </label>
          )}

          {hook.last_error && (
            <div className="error">{t("integ.lastError", formatDate(hook.last_error_at))} {hook.last_error}</div>
          )}

          <div className="row">
            <button className="primary" disabled={isBusy || !url.trim() || url.trim() === (hook.account || "")}>
              {t("dash.save")}
            </button>
            {hook.connected && (
              <>
                <button type="button" className="secondary" disabled={isBusy}
                        onClick={() => run(() => businessService.testWebhook(), t("integ.hook.testOk"))}>
                  {t("integ.hook.test")}
                </button>
                <button type="button" className="link danger" disabled={isBusy} onClick={removeWebhook}>
                  {t("integ.disconnect")}
                </button>
              </>
            )}
          </div>
        </form>

        <details>
          <summary>{t("integ.hook.example")}</summary>
          <pre className="code" dir="ltr">{WEBHOOK_EXAMPLE}</pre>
        </details>
      </div>
    </>
  );
}
