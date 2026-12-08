import { useRef, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { usePreferences } from "../../context/PreferencesContext";
import { getErrorMessage } from "../../services/api";
import { businessService } from "../../services/businessService";
import BotAvatar from "../ChatArea/BotAvatar";
import { DEFAULT_THEME, THEME_PRESETS, themeVars } from "../ChatArea/chatTheme";
import { avatarSrc, widgetStrings } from "../ChatArea/widgetStrings";

const COLORS = ["#6d4aff", "#2563eb", "#0d9488", "#16a34a", "#e11d48", "#ea580c", "#111827"];
const LANGUAGES = [
  { value: "en", label: "English" },
  { value: "he", label: "עברית (Hebrew)" },
  { value: "ru", label: "Русский (Russian)" },
];

function formFrom(business) {
  return {
    bot_name: business.bot_name || "",
    tagline: business.tagline || "",
    brand_color: business.brand_color,
    widget_language: business.widget_language,
    quick_replies: (business.quick_replies || []).map((r) => ({ label: r.label, url: r.url || "" })),
    cta_label: business.cta_label || "",
    cta_url: business.cta_url || "",
    widget_theme: { ...DEFAULT_THEME, ...(business.widget_theme || {}) },
  };
}

// A color field: the swatch opens the picker, the text shows the code
function ColorField({ label, value, onChange }) {
  return (
    <label className="color-field">
      <span className="swatch custom-color" style={{ background: value }}>
        <input type="color" value={value} onChange={(e) => onChange(e.target.value)} aria-label={label} />
      </span>
      <span>
        {label}
        <small dir="ltr">{value}</small>
      </span>
    </label>
  );
}

// A row of buttons where one is chosen (shape, side)
function Choice({ options, value, onChange, dir }) {
  return (
    <div className="choice" role="radiogroup" dir={dir}>
      {options.map((o) => (
        <button key={o.value} type="button" role="radio" aria-checked={value === o.value}
                className={value === o.value ? "selected" : ""} onClick={() => onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

// How the chat button and window look on the business's site, with a live preview
export default function WidgetAppearance() {
  const { business, setBusiness } = useAuth();
  const { t: tr } = usePreferences(); // `t` below is the widget's own texts (its language)
  const [form, setForm] = useState(() => formFrom(business));
  const [message, setMessage] = useState(null);
  const [isBusy, setIsBusy] = useState(false);
  const fileRef = useRef(null);

  const avatar = business.has_avatar
    ? avatarSrc(`/api/public/${business.slug}/avatar?v=${business.avatar_version}`)
    : null;
  const t = widgetStrings[form.widget_language] || widgetStrings.en;
  const isChanged = JSON.stringify(form) !== JSON.stringify(formFrom(business));
  const replies = form.quick_replies.filter((r) => r.label.trim());
  const theme = form.widget_theme;
  const preset = Object.keys(THEME_PRESETS).find(
    (name) => THEME_PRESETS[name].chat_bg === theme.chat_bg && THEME_PRESETS[name].bubble === theme.bubble,
  );
  const showCta = form.cta_label.trim() && form.cta_url.trim();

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

  function changeTheme(values) {
    change("widget_theme", { ...theme, ...values });
  }

  function changeReply(i, field, value) {
    change("quick_replies", form.quick_replies.map((r, j) => (j === i ? { ...r, [field]: value } : r)));
  }

  function save(e) {
    e.preventDefault();
    const body = {
      ...form,
      quick_replies: replies.map((r) => ({ label: r.label.trim(), url: r.url.trim() || null })),
      // Both or none: a button without a link (or a link without text) is not shown
      cta_label: showCta ? form.cta_label.trim() : "",
      cta_url: showCta ? form.cta_url.trim() : "",
    };
    run(async () => {
      const updated = await businessService.updateBusiness(body);
      setForm(formFrom(updated));
      return updated;
    }, tr("look.saved"));
  }

  function uploadIcon(e) {
    const file = e.target.files[0];
    e.target.value = "";
    if (file) run(() => businessService.uploadAvatar(file), tr("look.iconUploaded"));
  }

  return (
    <div className="card appearance">
      <h2>{tr("look.title")}</h2>

      <div className="appearance-grid">
        <form className="form" onSubmit={save}>
          <label>
            {tr("look.botName")}
            <input dir="auto" value={form.bot_name} onChange={(e) => change("bot_name", e.target.value)} maxLength={50}
                   placeholder={business.name} />
            <small>{tr("look.botNameHint")}</small>
          </label>

          <label>
            {tr("look.tagline")}
            <input dir="auto" value={form.tagline} onChange={(e) => change("tagline", e.target.value)} maxLength={100}
                   placeholder={tr("look.taglinePh")} />
            <small>{tr("look.taglineHint")}</small>
          </label>

          <div className="field">
            <span className="field-label">{tr("look.quick")}</span>
            {form.quick_replies.map((r, i) => (
              <div key={i} className="quick-row">
                <input dir="auto" value={r.label} maxLength={60} placeholder={tr("look.quickLabel")}
                       onChange={(e) => changeReply(i, "label", e.target.value)} aria-label={tr("look.quickLabel")} />
                <input dir="ltr" value={r.url} maxLength={500} placeholder={tr("look.quickUrl")}
                       onChange={(e) => changeReply(i, "url", e.target.value)} aria-label={tr("look.quickUrl")} />
                <button type="button" className="link danger" aria-label={tr("look.remove")}
                        onClick={() => change("quick_replies", form.quick_replies.filter((_, j) => j !== i))}>✕</button>
              </div>
            ))}
            {form.quick_replies.length < 3 && (
              <button type="button" className="link add-quick"
                      onClick={() => change("quick_replies", [...form.quick_replies, { label: "", url: "" }])}>
                + {tr("look.addQuick")}
              </button>
            )}
            <small>{tr("look.quickHint")}</small>
          </div>

          <div className="field">
            <span className="field-label">{tr("look.cta")}</span>
            <div className="quick-row two">
              <input dir="auto" value={form.cta_label} maxLength={60} placeholder={tr("look.ctaLabel")}
                     onChange={(e) => change("cta_label", e.target.value)} aria-label={tr("look.ctaLabel")} />
              <input dir="ltr" value={form.cta_url} maxLength={500} placeholder="https://…"
                     onChange={(e) => change("cta_url", e.target.value)} aria-label={tr("look.ctaUrl")} />
            </div>
            <small>{tr("look.ctaHint")}</small>
          </div>

          <div className="field">
            <span className="field-label">{tr("look.color")}</span>
            <div className="swatches">
              {COLORS.map((c) => (
                <button key={c} type="button" className={`swatch ${form.brand_color === c ? "selected" : ""}`}
                        style={{ background: c }} onClick={() => change("brand_color", c)} aria-label={c} />
              ))}
              <label className="swatch custom" title={tr("look.anyColor")}>
                <input type="color" value={form.brand_color} onChange={(e) => change("brand_color", e.target.value)} />
              </label>
            </div>
            <small>{tr("look.colorHint")}</small>
          </div>

          <div className="field">
            <span className="field-label">{tr("look.theme")}</span>
            <Choice
              value={preset || "custom"}
              onChange={(name) => name !== "custom" && changeTheme(THEME_PRESETS[name])}
              options={[
                { value: "light", label: tr("look.light") },
                { value: "dark", label: tr("look.dark") },
                ...(preset ? [] : [{ value: "custom", label: tr("look.custom") }]),
              ]}
            />
            <div className="color-fields">
              <ColorField label={tr("look.chatBg")} value={theme.chat_bg} onChange={(v) => changeTheme({ chat_bg: v })} />
              <ColorField label={tr("look.bubble")} value={theme.bubble} onChange={(v) => changeTheme({ bubble: v })} />
            </div>
            <small>{tr("look.themeHint")}</small>
          </div>

          <div className="field">
            <span className="field-label">{tr("look.corners")}</span>
            <Choice value={theme.radius} onChange={(v) => changeTheme({ radius: v })} options={[
              { value: "round", label: tr("look.round") },
              { value: "medium", label: tr("look.medium") },
              { value: "square", label: tr("look.square") },
            ]} />
          </div>

          <div className="field">
            <span className="field-label">{tr("look.teaser")}</span>
            <label className="toggle">
              <input type="checkbox" checked={theme.teaser !== false}
                     onChange={(e) => changeTheme({ teaser: e.target.checked })} />
              {tr("look.teaserOn")}
            </label>
            {theme.teaser !== false && (
              <input dir="auto" value={theme.teaser_text || ""} maxLength={160} aria-label={tr("look.teaserText")}
                     placeholder={business.greeting || t.greeting(business.name)}
                     onChange={(e) => changeTheme({ teaser_text: e.target.value })} />
            )}
            <small>{tr("look.teaserHint")}</small>
          </div>

          <div className="field">
            <span className="field-label">{tr("look.side")}</span>
            {/* left is on the left in every language */}
            <Choice dir="ltr" value={theme.position} onChange={(v) => changeTheme({ position: v })} options={[
              { value: "left", label: tr("look.left") },
              { value: "right", label: tr("look.right") },
            ]} />
          </div>

          <label>
            {tr("look.language")}
            <select value={form.widget_language} onChange={(e) => change("widget_language", e.target.value)}>
              {LANGUAGES.map((l) => <option key={l.value} value={l.value}>{l.label}</option>)}
            </select>
            <small>{tr("look.languageHint")}</small>
          </label>

          <div className="field">
            <span className="field-label">{tr("look.icon")}</span>
            <div className="row">
              <label className={`secondary ${isBusy ? "disabled" : ""}`}>
                {business.has_avatar ? tr("look.changeIcon") : tr("look.uploadIcon")}
                <input ref={fileRef} type="file" accept="image/png,image/jpeg,image/webp,image/gif"
                       onChange={uploadIcon} hidden disabled={isBusy} />
              </label>
              {Boolean(business.has_avatar) && (
                <button type="button" className="link danger" disabled={isBusy}
                        onClick={() => run(() => businessService.deleteAvatar(), tr("look.iconRemoved"))}>
                  {tr("look.remove")}
                </button>
              )}
            </div>
            <small>{tr("look.iconHint")}</small>
          </div>

          {message && <div className={message.ok ? "success" : "error"}>{message.text}</div>}
          <button className="primary" disabled={isBusy || !isChanged}>{tr("dash.save")}</button>
        </form>

        {/* Live preview: the open chat window above the round button */}
        <div className={`preview side-${theme.position}`} style={themeVars(form.brand_color, theme)} dir={t.dir}
             aria-label={tr("look.preview")}>
          <div className="preview-window">
            <div className="preview-header">
              <span className="preview-avatar"><BotAvatar src={avatar} size={avatar ? 36 : 26} /></span>
              <div>
                <strong>{form.bot_name || business.name}</strong>
                <small><span className="dot" />{t.online}</small>
              </div>
              <span className="preview-close">✕</span>
            </div>
            <div className="preview-body">
              <div className="preview-welcome">
                <span className="preview-big-avatar"><BotAvatar src={avatar} size={avatar ? 52 : 34} /></span>
                <strong dir="auto">{form.bot_name || business.name}</strong>
                {(form.tagline || form.bot_name) && <small dir="auto">{form.tagline || business.name}</small>}
                <p dir="auto">{business.greeting || t.greeting(business.name)}</p>
                {replies.length > 0 && (
                  <ul>
                    {replies.map((r, i) => <li key={i} dir="auto"><span>{r.label}</span><span aria-hidden="true">›</span></li>)}
                  </ul>
                )}
              </div>
            </div>
            {showCta && (
              <div className="preview-cta" dir="auto">{form.cta_label}<span aria-hidden="true">→</span></div>
            )}
            <div className="preview-input">
              <span>{t.placeholder}</span>
              <span className="preview-send" />
            </div>
          </div>
          <div className={`preview-launcher ${avatar ? "has-logo" : ""}`}>
            {avatar ? <img src={avatar} alt="" /> : <BotAvatar size={34} />}
          </div>
        </div>
      </div>
    </div>
  );
}
