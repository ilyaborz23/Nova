import { useRef, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { getErrorMessage } from "../../services/api";
import { businessService } from "../../services/businessService";
import BotAvatar from "../ChatArea/BotAvatar";
import { avatarSrc, widgetStrings } from "../ChatArea/widgetStrings";

const COLORS = ["#6d4aff", "#2563eb", "#0d9488", "#16a34a", "#e11d48", "#ea580c", "#111827"];
const LANGUAGES = [
  { value: "en", label: "English" },
  { value: "he", label: "עברית (Hebrew)" },
  { value: "ru", label: "Русский (Russian)" },
];

// How the chat button and window look on the business's site, with a live preview
export default function WidgetAppearance() {
  const { business, setBusiness } = useAuth();
  const [form, setForm] = useState({
    bot_name: business.bot_name || "",
    brand_color: business.brand_color,
    widget_language: business.widget_language,
  });
  const [message, setMessage] = useState(null);
  const [isBusy, setIsBusy] = useState(false);
  const fileRef = useRef(null);

  const avatar = business.has_avatar
    ? avatarSrc(`/api/public/${business.slug}/avatar?v=${business.avatar_version}`)
    : null;
  const t = widgetStrings[form.widget_language] || widgetStrings.en;
  const isChanged =
    form.bot_name !== (business.bot_name || "") ||
    form.brand_color !== business.brand_color ||
    form.widget_language !== business.widget_language;

  function change(name, value) {
    setForm({ ...form, [name]: value });
    setMessage(null);
  }

  async function run(action, successText) {
    setIsBusy(true);
    setMessage(null);
    try {
      setBusiness(await action());
      setMessage({ ok: true, text: successText });
    } catch (err) {
      setMessage({ ok: false, text: getErrorMessage(err) });
    } finally {
      setIsBusy(false);
    }
  }

  function save(e) {
    e.preventDefault();
    run(() => businessService.updateBusiness(form), "Saved. Your site shows the new look on the next page load.");
  }

  function uploadIcon(e) {
    const file = e.target.files[0];
    e.target.value = "";
    if (file) run(() => businessService.uploadAvatar(file), "Icon uploaded.");
  }

  return (
    <div className="card appearance">
      <h2>Chat button and window</h2>

      <div className="appearance-grid">
        <form className="form" onSubmit={save}>
          <label>
            Assistant name
            <input value={form.bot_name} onChange={(e) => change("bot_name", e.target.value)} maxLength={50}
                   placeholder={business.name} />
            <small>Shown in the chat header, e.g. "Chen" or "Dana from Bella"</small>
          </label>

          <div className="field">
            <span className="field-label">Color</span>
            <div className="swatches">
              {COLORS.map((c) => (
                <button key={c} type="button" className={`swatch ${form.brand_color === c ? "selected" : ""}`}
                        style={{ background: c }} onClick={() => change("brand_color", c)} aria-label={c} />
              ))}
              <label className="swatch custom" title="Any color">
                <input type="color" value={form.brand_color} onChange={(e) => change("brand_color", e.target.value)} />
              </label>
            </div>
          </div>

          <label>
            Chat language
            <select value={form.widget_language} onChange={(e) => change("widget_language", e.target.value)}>
              {LANGUAGES.map((l) => <option key={l.value} value={l.value}>{l.label}</option>)}
            </select>
            <small>Buttons and hints of the chat. The assistant always answers in the customer's language.</small>
          </label>

          <div className="field">
            <span className="field-label">Icon</span>
            <div className="row">
              <label className={`secondary ${isBusy ? "disabled" : ""}`}>
                {business.has_avatar ? "Change icon" : "Upload your logo"}
                <input ref={fileRef} type="file" accept="image/png,image/jpeg,image/webp,image/gif"
                       onChange={uploadIcon} hidden disabled={isBusy} />
              </label>
              {business.has_avatar && (
                <button type="button" className="link danger" disabled={isBusy}
                        onClick={() => run(() => businessService.deleteAvatar(), "Back to the default icon.")}>
                  Remove
                </button>
              )}
            </div>
            <small>A square PNG, JPEG or WEBP, up to 512 KB. Without it the button shows a smiling chat bubble.</small>
          </div>

          {message && <div className={message.ok ? "success" : "error"}>{message.text}</div>}
          <button className="primary" disabled={isBusy || !isChanged}>Save</button>
        </form>

        {/* Live preview: the open chat window above the round button */}
        <div className="preview" style={{ "--brand": form.brand_color }} dir={t.dir} aria-label="Preview">
          <div className="preview-window">
            <div className="preview-header">
              <span className="preview-avatar"><BotAvatar src={avatar} size={avatar ? 36 : 26} /></span>
              <div>
                <strong>{form.bot_name || business.name}</strong>
                <small><span className="dot" />{form.bot_name ? business.name : t.online}</small>
              </div>
              <span className="preview-close">✕</span>
            </div>
            <div className="preview-body">
              <div className="preview-bubble" dir="auto">{business.greeting || t.greeting(business.name)}</div>
            </div>
            <div className="preview-input">
              <span>{t.placeholder}</span>
              <span className="preview-send" />
            </div>
          </div>
          <div className="preview-launcher">
            {avatar ? <img src={avatar} alt="" /> : <BotAvatar size={34} />}
          </div>
        </div>
      </div>
    </div>
  );
}
