import { useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { getErrorMessage } from "../../services/api";
import { businessService } from "../../services/businessService";

const timezones = Intl.supportedValuesOf?.("timeZone") ?? [];

const fields = [
  { name: "name", label: "Business name", required: true, maxLength: 100 },
  { name: "slug", label: "Chat address", required: true, minLength: 3, maxLength: 60,
    pattern: "[a-z0-9]+(-[a-z0-9]+)*", hint: "Your chat link: /chat/<address>. Latin letters, digits and dashes" },
  { name: "description", label: "About the business", textarea: true, maxLength: 5000,
    placeholder: "Who you are, what you do, where you are, how to reach you" },
  { name: "services", label: "Services and prices", textarea: true, maxLength: 5000,
    placeholder: "Men's haircut - 90 NIS, 30 min\nWomen's haircut - 180 NIS, 60 min" },
  { name: "working_hours", label: "Working hours", maxLength: 255, placeholder: "Sun-Thu 09:00-19:00, Fri 09:00-14:00",
    hint: "The bot books only inside these hours" },
  { name: "greeting", label: "Greeting", maxLength: 255, placeholder: "Hi! How can I help you today?",
    hint: "The first message customers see" },
  { name: "tone", label: "Tone of voice", maxLength: 255, placeholder: "Friendly and short, use emoji" },
];

export default function Settings() {
  const { business, setBusiness } = useAuth();
  const [form, setForm] = useState(() =>
    Object.fromEntries(["timezone", ...fields.map((f) => f.name)].map((k) => [k, business[k] ?? ""]))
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
      setBusiness(await businessService.updateBusiness(form));
      setMessage({ ok: true, text: "Saved. The bot uses the new details right away." });
    } catch (err) {
      setMessage({ ok: false, text: getErrorMessage(err) });
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <>
      <h1>Business settings</h1>
      <p className="muted">The assistant answers customers from these details and from your knowledge base.</p>

      <form className="card form" onSubmit={save}>
        {fields.map((f) => (
          <label key={f.name}>
            {f.label}
            {f.textarea ? (
              <textarea name={f.name} value={form[f.name]} onChange={change} rows={5}
                        maxLength={f.maxLength} placeholder={f.placeholder} />
            ) : (
              <input name={f.name} value={form[f.name]} onChange={change} required={f.required}
                     minLength={f.minLength} maxLength={f.maxLength} pattern={f.pattern} placeholder={f.placeholder} />
            )}
            {f.hint && <small>{f.hint}</small>}
          </label>
        ))}

        <label>
          Time zone
          <input name="timezone" value={form.timezone} onChange={change} list="timezones" required />
          <datalist id="timezones">
            {timezones.map((tz) => <option key={tz} value={tz} />)}
          </datalist>
          <small>Booking times are in this time zone, e.g. Asia/Jerusalem</small>
        </label>

        {message && <div className={message.ok ? "success" : "error"}>{message.text}</div>}
        <button className="primary" disabled={isSaving}>{isSaving ? "Saving…" : "Save"}</button>
      </form>
    </>
  );
}
