import { Fragment, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { usePreferences } from "../../context/PreferencesContext";
import { getErrorMessage } from "../../services/api";
import { businessService } from "../../services/businessService";
import NotificationSettings from "./NotificationSettings";
import OpeningHours from "./OpeningHours";
import TimezoneSelect from "./TimezoneSelect";

// label / placeholder / hint are keys in i18n/strings.js
const fields = [
  { name: "name", label: "settings.name", required: true, maxLength: 100 },
  { name: "slug", label: "settings.slug", required: true, minLength: 3, maxLength: 60, ltr: true,
    pattern: "[a-z0-9]+(-[a-z0-9]+)*", hint: "settings.slugHint" },
  { name: "description", label: "settings.description", textarea: true, maxLength: 5000,
    placeholder: "settings.descriptionPh" },
  { name: "services", label: "settings.services", textarea: true, maxLength: 5000, placeholder: "settings.servicesPh" },
  { name: "working_hours", label: "settings.hours", maxLength: 255, placeholder: "settings.hoursPh",
    hint: "settings.hoursHint" },
  { name: "greeting", label: "settings.greeting", maxLength: 255, placeholder: "settings.greetingPh",
    hint: "settings.greetingHint" },
  { name: "tone", label: "settings.tone", maxLength: 255, placeholder: "settings.tonePh" },
];

export default function Settings() {
  const { business, setBusiness } = useAuth();
  const { t } = usePreferences();
  const [form, setForm] = useState(() =>
    ({
      ...Object.fromEntries(["timezone", ...fields.map((f) => f.name)].map((k) => [k, business[k] ?? ""])),
      opening_hours: business.opening_hours ?? null,
      bookings_enabled: Boolean(business.bookings_enabled ?? true),
    })
  );
  const [message, setMessage] = useState(null);
  const [isSaving, setIsSaving] = useState(false);

  function change(e) {
    setForm({ ...form, [e.target.name]: e.target.value });
    setMessage(null);
  }

  async function save(e) {
    e.preventDefault();
    setIsSaving(true);
    try {
      // Booking hours are sent only once the owner set them (null would mean "no change" anyway)
      const { opening_hours: hours, ...rest } = form;
      setBusiness(await businessService.updateBusiness(hours ? form : rest));
      setMessage({ ok: true, text: t("settings.saved") });
    } catch (err) {
      setMessage({ ok: false, text: getErrorMessage(err) });
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <>
      <h1>{t("settings.title")}</h1>
      <p className="muted">{t("settings.intro")}</p>

      <form className="card form" onSubmit={save}>
        {fields.map((f) => (
          <Fragment key={f.name}>
          <label>
            {t(f.label)}
            {f.textarea ? (
              <textarea name={f.name} value={form[f.name]} onChange={change} rows={5} dir="auto"
                        maxLength={f.maxLength} placeholder={f.placeholder && t(f.placeholder)} />
            ) : (
              <input name={f.name} value={form[f.name]} onChange={change} required={f.required}
                     dir={f.ltr ? "ltr" : "auto"} minLength={f.minLength} maxLength={f.maxLength}
                     pattern={f.pattern} placeholder={f.placeholder && t(f.placeholder)} />
            )}
            {f.hint && <small>{t(f.hint)}</small>}
          </label>
          {f.name === "working_hours" && (
            <>
              <label className="toggle">
                <input type="checkbox" checked={form.bookings_enabled}
                       onChange={(e) => { setForm({ ...form, bookings_enabled: e.target.checked }); setMessage(null); }} />
                <span>{t("settings.bookings")} <small>{t("settings.bookingsHint")}</small></span>
              </label>
              {form.bookings_enabled && (
                <OpeningHours value={form.opening_hours}
                              onChange={(hours) => { setForm({ ...form, opening_hours: hours }); setMessage(null); }} />
              )}
            </>
          )}
          </Fragment>
        ))}

        <TimezoneSelect value={form.timezone} onChange={change} />

        {message && <div className={message.ok ? "success" : "error"}>{message.text}</div>}
        <button className="primary" disabled={isSaving}>{isSaving ? t("dash.saving") : t("dash.save")}</button>
      </form>

      <NotificationSettings />
    </>
  );
}
