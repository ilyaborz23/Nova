import { usePreferences } from "../../context/PreferencesContext";

// Israel's week: Sunday first
const DAYS = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"];
const DEFAULT_DAYS = {
  sun: ["09:00", "18:00"], mon: ["09:00", "18:00"], tue: ["09:00", "18:00"], wed: ["09:00", "18:00"],
  thu: ["09:00", "18:00"], fri: ["09:00", "13:00"], sat: null,
};

// Day names in the dashboard's language: 1 Jan 2023 was a Sunday
function dayName(index, lang) {
  return new Intl.DateTimeFormat(lang, { weekday: "long", timeZone: "UTC" }).format(new Date(Date.UTC(2023, 0, 1 + index)));
}

// Booking hours by weekday. When on, the bot books only inside them (checked on the server too).
// value: { enabled, days: { sun: ["09:00", "18:00"], ..., sat: null } } or null
export default function OpeningHours({ value, onChange }) {
  const { t, lang } = usePreferences();
  const hours = value?.days ? value : { enabled: false, days: DEFAULT_DAYS };
  const days = { ...DEFAULT_DAYS, ...hours.days };

  function setDay(day, dayHours) {
    onChange({ ...hours, days: { ...days, [day]: dayHours } });
  }

  return (
    <fieldset className="opening-hours">
      <label className="toggle-row">
        <input type="checkbox" checked={hours.enabled}
               onChange={(e) => onChange({ ...hours, days, enabled: e.target.checked })} />
        <span>
          {t("hours.enable")}
          <small>{t("hours.enableHint")}</small>
        </span>
      </label>

      {hours.enabled && (
        <div className="days">
          {DAYS.map((day, i) => {
            const open = Boolean(days[day]);
            return (
              <div key={day} className={`day ${open ? "" : "closed"}`}>
                <label className="day-name">
                  <input type="checkbox" checked={open}
                         onChange={(e) => setDay(day, e.target.checked ? DEFAULT_DAYS.sun : null)} />
                  {dayName(i, lang)}
                </label>
                {open ? (
                  <span className="times" dir="ltr">
                    <input type="time" value={days[day][0]} required aria-label={`${dayName(i, lang)} ${t("hours.from")}`}
                           onChange={(e) => setDay(day, [e.target.value, days[day][1]])} />
                    <span>–</span>
                    <input type="time" value={days[day][1]} required aria-label={`${dayName(i, lang)} ${t("hours.to")}`}
                           onChange={(e) => setDay(day, [days[day][0], e.target.value])} />
                  </span>
                ) : (
                  <span className="muted">{t("hours.closed")}</span>
                )}
              </div>
            );
          })}
        </div>
      )}
    </fieldset>
  );
}
