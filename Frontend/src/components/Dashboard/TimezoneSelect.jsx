import { usePreferences } from "../../context/PreferencesContext";

// The zones most Nova customers need, with names people recognize; every other zone is listed below them
const POPULAR = [
  { tz: "Asia/Jerusalem", en: "Israel", he: "ישראל" },
  { tz: "Europe/London", en: "London", he: "לונדון" },
  { tz: "Europe/Paris", en: "Paris, Berlin, Rome", he: "פריז, ברלין, רומא" },
  { tz: "Europe/Kyiv", en: "Kyiv", he: "קייב" },
  { tz: "Europe/Moscow", en: "Moscow", he: "מוסקבה" },
  { tz: "Asia/Dubai", en: "Dubai", he: "דובאי" },
  { tz: "America/New_York", en: "New York", he: "ניו יורק" },
  { tz: "America/Los_Angeles", en: "Los Angeles", he: "לוס אנג'לס" },
  { tz: "UTC", en: "UTC", he: "UTC" },
];

const ALL = Intl.supportedValuesOf?.("timeZone") ?? [];

// "GMT+2" for a zone, right now (it changes with summer time)
function offset(tz) {
  try {
    return new Intl.DateTimeFormat("en-US", { timeZone: tz, timeZoneName: "shortOffset" })
      .formatToParts(new Date())
      .find((p) => p.type === "timeZoneName")?.value || "";
  } catch {
    return "";
  }
}

function timeNow(tz, lang) {
  try {
    return new Intl.DateTimeFormat(lang === "he" ? "he-IL" : "en-GB", {
      timeZone: tz, weekday: "short", hour: "2-digit", minute: "2-digit",
    }).format(new Date());
  } catch {
    return "";
  }
}

// The business's time zone: booking times and "today" in the chat follow it
export default function TimezoneSelect({ value, onChange, name = "timezone" }) {
  const { t, lang } = usePreferences();
  const popular = POPULAR.map((p) => p.tz);
  const others = ALL.filter((tz) => !popular.includes(tz));
  // a zone saved earlier that this browser doesn't list still shows as chosen
  if (value && !popular.includes(value) && !others.includes(value)) others.unshift(value);

  return (
    <label>
      {t("settings.timezone")}
      <select name={name} value={value} onChange={onChange} required>
        <optgroup label={t("settings.tzPopular")}>
          {POPULAR.map((p) => (
            <option key={p.tz} value={p.tz}>{`${p[lang] || p.en} · ${offset(p.tz)}`}</option>
          ))}
        </optgroup>
        <optgroup label={t("settings.tzAll")}>
          {others.map((tz) => (
            <option key={tz} value={tz}>{`${tz.replaceAll("_", " ")} · ${offset(tz)}`}</option>
          ))}
        </optgroup>
      </select>
      <small>
        {t("settings.timezoneHint")}
        {value && ` ${t("settings.tzNow")} ${timeNow(value, lang)}`}
      </small>
    </label>
  );
}
