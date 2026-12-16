import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { usePreferences } from "../../context/PreferencesContext";
import { getErrorMessage } from "../../services/api";
import { businessService, formatTime } from "../../services/businessService";
import CrmFreeTimes from "./CrmFreeTimes";
import WhatsAppConnect from "./WhatsAppConnect";

const DAYS_BEFORE_END = 14; // from then on the owner is asked to connect WhatsApp again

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

// Connections to the owner's other systems: Instagram and WhatsApp (the bot answers customers there),
// Google Calendar and any CRM (both: free times, then the booking is written there)
export default function Integrations() {
  const { t } = usePreferences();
  const [searchParams, setSearchParams] = useSearchParams();
  const [data, setData] = useState(null);
  const [whatsappEnds, setWhatsappEnds] = useState(false);
  const [url, setUrl] = useState("");
  // Back from Google's or Instagram's page: ?google=connected | cancelled | error&detail=...
  const [message, setMessage] = useState(() => {
    const service = ["google", "instagram"].find((s) => searchParams.get(s));
    const result = service && searchParams.get(service);
    if (!["connected", "cancelled", "error"].includes(result)) return null;
    const detail = searchParams.get("detail");
    return { ok: result === "connected", text: t(`integ.${service}.${result}`) + (detail ? ` ${detail}` : "") };
  });
  const [isBusy, setIsBusy] = useState(false);
  const [copied, setCopied] = useState(false);

  function load() {
    return businessService.getIntegrations().then((d) => {
      setData(d);
      const ends = d.whatsapp.expires_at;
      setWhatsappEnds(Boolean(ends) && new Date(`${ends}Z`) - Date.now() < DAYS_BEFORE_END * 86400000);
      setUrl(d.webhook.account || "");
    });
  }

  useEffect(() => {
    load().catch((err) => setMessage({ ok: false, text: getErrorMessage(err) }));
    if (searchParams.get("google") || searchParams.get("instagram")) setSearchParams({}, { replace: true }); // a reload must not show it again
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function run(action, successText) {
    setIsBusy(true);
    setMessage(null);
    try {
      const result = await action();
      await load();
      if (successText) setMessage({ ok: true, text: typeof successText === "function" ? successText(result) : successText });
    } catch (err) {
      setMessage({ ok: false, text: getErrorMessage(err) });
      load().catch(() => {});
    } finally {
      setIsBusy(false);
    }
  }

  // `start` gives the address of Google's / Instagram's page; from there the owner comes back here
  async function connect(start) {
    setIsBusy(true);
    setMessage(null);
    try {
      window.location.href = await start();
    } catch (err) {
      setMessage({ ok: false, text: getErrorMessage(err) });
      setIsBusy(false);
    }
  }

  const connectGoogle = () => connect(() => businessService.startGoogleCalendar());
  const connectInstagram = () => connect(() => businessService.startInstagram());

  function disconnectChannel(channel) {
    if (!confirm(t("integ.channel.confirmDisconnect"))) return;
    run(() => businessService.disconnectChannel(channel), t("integ.channel.disconnected"));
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

  const { instagram, whatsapp } = data;
  const showError = (text) => setMessage({ ok: false, text });
  const google = data.google_calendar;
  const hook = data.webhook;

  return (
    <>
      <h1>{t("integ.title")}</h1>
      <p className="muted">{t("integ.intro")}</p>
      {message && <div className={message.ok ? "success" : "error"}>{message.text}</div>}

      <div className="card integration">
        <div className="integration-head">
          <h2>Instagram</h2>
          <span className={`badge ${instagram.connected ? "on" : ""}`}>
            {instagram.connected ? t("integ.connected") : t("integ.notConnected")}
          </span>
        </div>
        <p className="muted">{t("integ.instagram.text")}</p>
        {instagram.connected ? (
          <>
            <p>{t("integ.google.account")} <strong dir="ltr">{instagram.account}</strong></p>
            {instagram.last_error && (
              <div className="error">{t("integ.lastError", formatTime(instagram.last_error_at))} {instagram.last_error}</div>
            )}
            <div className="row">
              <button className="secondary" disabled={isBusy || !instagram.available} onClick={connectInstagram}>
                {t("integ.google.reconnect")}
              </button>
              <button className="link danger" disabled={isBusy} onClick={() => disconnectChannel("instagram")}>
                {t("integ.disconnect")}
              </button>
            </div>
          </>
        ) : instagram.available ? (
          <button className="primary" disabled={isBusy} onClick={connectInstagram}>{t("integ.instagram.connect")}</button>
        ) : (
          <p className="muted"><small>{t("integ.serverOff")}</small></p>
        )}
      </div>

      <div className="card integration">
        <div className="integration-head">
          <h2>WhatsApp</h2>
          <span className={`badge ${whatsapp.connected ? "on" : ""}`}>
            {whatsapp.connected ? t("integ.connected") : t("integ.notConnected")}
          </span>
        </div>
        <p className="muted">{t("integ.whatsapp.text")}</p>
        {whatsapp.connected ? (
          <>
            <p>{t("integ.whatsapp.number")} <strong dir="ltr">{whatsapp.account}</strong></p>
            {whatsapp.last_error && (
              <div className="error">{t("integ.lastError", formatTime(whatsapp.last_error_at))} {whatsapp.last_error}</div>
            )}
            {whatsappEnds && <div className="error">{t("integ.whatsapp.ends")}</div>}
            <div className="row">
              {whatsapp.signup && (
                <WhatsAppConnect signup={whatsapp.signup} label={t("integ.google.reconnect")} isBusy={isBusy} run={run}
                                 onError={showError} />
              )}
              <button className="link danger" disabled={isBusy} onClick={() => disconnectChannel("whatsapp")}>
                {t("integ.disconnect")}
              </button>
            </div>
          </>
        ) : whatsapp.signup ? (
          <>
            <p className="muted"><small>{t("integ.whatsapp.how")}</small></p>
            <WhatsAppConnect signup={whatsapp.signup} label={t("integ.whatsapp.connect")} isBusy={isBusy} run={run}
                             onError={showError} />
          </>
        ) : (
          <p className="muted"><small>{t(whatsapp.available ? "integ.whatsapp.ask" : "integ.serverOff")}</small></p>
        )}
      </div>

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
              <div className="error">{t("integ.lastError", formatTime(google.last_error_at))} {google.last_error}</div>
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

      {/* Few businesses have a CRM: closed, unless something is connected there */}
      <details className="card crm" open={hook.connected || data.availability.connected || undefined}>
        <summary>{t("integ.crm.title")}</summary>
        <div className="integration">
          <p className="muted">{t("integ.crm.text")}</p>

          <CrmFreeTimes key={data.availability.account || ""} state={data.availability} isBusy={isBusy} run={run} />

          <div className="integration-head">
            <h3>{t("integ.hook.title")}</h3>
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
              <div className="error">{t("integ.lastError", formatTime(hook.last_error_at))} {hook.last_error}</div>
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
      </details>
    </>
  );
}
