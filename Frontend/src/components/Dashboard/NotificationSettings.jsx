import { useEffect, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { usePreferences } from "../../context/PreferencesContext";
import { getErrorMessage } from "../../services/api";
import { businessService } from "../../services/businessService";

const LANGUAGES = [
  { value: "he", label: "עברית (Hebrew)" },
  { value: "en", label: "English" },
  { value: "ru", label: "Русский (Russian)" },
];
const EVENTS = ["notify_leads", "notify_bookings", "notify_handoff"];

function formFrom(business) {
  return {
    notify_email: business.notify_email || "",
    notify_whatsapp: business.notify_whatsapp ? `+${business.notify_whatsapp}` : "",
    notify_language: business.notify_language || "he",
    ...Object.fromEntries(EVENTS.map((e) => [e, Boolean(business[e])])),
  };
}

// Where and about what the owner is told: new leads, bookings, customers asking for a person
export default function NotificationSettings() {
  const { business, setBusiness } = useAuth();
  const { t } = usePreferences();
  const [form, setForm] = useState(() => formFrom(business));
  const [channels, setChannels] = useState(null); // which channels the Nova server can send on
  const [message, setMessage] = useState(null);
  const [isBusy, setIsBusy] = useState(false);

  useEffect(() => {
    businessService.getNotificationChannels().then(setChannels).catch(() => setChannels(null));
  }, []);

  const saved = formFrom(business);
  const isChanged = Object.keys(form).some((k) => form[k] !== saved[k]);

  function change(name, value) {
    setForm({ ...form, [name]: value });
    setMessage(null);
  }

  async function save(e) {
    e.preventDefault();
    setIsBusy(true);
    try {
      const updated = await businessService.updateBusiness(form);
      setBusiness(updated);
      setForm(formFrom(updated));
      setMessage({ ok: true, text: t("notify.saved") });
    } catch (err) {
      setMessage({ ok: false, text: getErrorMessage(err) });
    } finally {
      setIsBusy(false);
    }
  }

  async function sendTest() {
    setIsBusy(true);
    setMessage(null);
    try {
      const result = await businessService.sendTestNotification();
      const lines = ["email", "whatsapp"]
        .filter((channel) => result[channel] !== "off")
        .map((channel) => `${t(`notify.${channel}`)}: ${result[channel] === "sent" ? t("notify.testSent") : result[channel]}`);
      const ok = lines.length > 0 && Object.values(result).every((r) => r === "sent" || r === "off");
      setMessage({ ok, text: lines.length ? lines.join(" · ") : t("notify.testNothing") });
    } catch (err) {
      setMessage({ ok: false, text: getErrorMessage(err) });
    } finally {
      setIsBusy(false);
    }
  }

  return (
    <div className="card notifications">
      <h2>{t("notify.title")}</h2>
      <p className="muted">{t("notify.intro")}</p>

      <form className="form" onSubmit={save}>
        <label>
          {t("notify.email")}
          <input type="email" dir="ltr" value={form.notify_email} maxLength={255}
                 onChange={(e) => change("notify_email", e.target.value)} placeholder="owner@example.com" />
          <small>{channels && !channels.email ? t("notify.serverOff") : t("notify.emailHint")}</small>
        </label>

        {/* WhatsApp is off unless this Nova server has a WhatsApp Business account set up */}
        {channels?.whatsapp && (
          <label>
            {t("notify.whatsapp")}
            <input type="tel" dir="ltr" value={form.notify_whatsapp} maxLength={30}
                   onChange={(e) => change("notify_whatsapp", e.target.value)} placeholder="+972 52 123 4567" />
            <small>{t("notify.whatsappHint")}</small>
          </label>
        )}

        <div className="field">
          <span className="field-label">{t("notify.events")}</span>
          {EVENTS.map((e) => (
            <label key={e} className="toggle">
              <input type="checkbox" checked={form[e]} onChange={(ev) => change(e, ev.target.checked)} />
              {t(`notify.${e}`)}
            </label>
          ))}
        </div>

        <label>
          {t("notify.language")}
          <select value={form.notify_language} onChange={(e) => change("notify_language", e.target.value)}>
            {LANGUAGES.map((l) => <option key={l.value} value={l.value}>{l.label}</option>)}
          </select>
        </label>

        {message && <div className={message.ok ? "success" : "error"}>{message.text}</div>}
        <div className="row">
          <button className="primary" disabled={isBusy || !isChanged}>{t("dash.save")}</button>
          <button type="button" className="secondary" disabled={isBusy || isChanged} onClick={sendTest}
                  title={isChanged ? t("notify.saveFirst") : undefined}>
            {t("notify.test")}
          </button>
        </div>
      </form>
    </div>
  );
}
