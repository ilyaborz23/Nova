import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { usePreferences } from "../../context/PreferencesContext";
import { getErrorMessage } from "../../services/api";
import { businessService } from "../../services/businessService";

export default function Overview() {
  const { business } = useAuth();
  const { t, lang } = usePreferences();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      businessService.getBookings(),
      businessService.getLeads(),
      businessService.getDocuments(),
      businessService.getUsage(),
    ])
      .then(([bookings, leads, documents, usage]) => setData({
        upcoming: bookings.filter((b) => b.status !== "cancelled" && new Date(b.starts_at) > new Date()).length,
        leads, documents, usage,
      }))
      .catch((err) => setError(getErrorMessage(err)));
  }, []);

  if (error) return <div className="error">{error}</div>;
  if (!data) return <p className="muted">{t("dash.loading")}</p>;

  const stats = [
    { label: t("overview.bookings"), value: data.upcoming, to: "bookings" },
    { label: t("overview.leads"), value: data.leads.length, to: "leads" },
    { label: t("overview.conversations"), value: data.usage.total_conversations, to: "conversations" },
    { label: t("overview.documents"), value: data.documents.length, to: "knowledge" },
  ];

  const { usage } = data;
  const usedPercent = Math.min(100, Math.round((usage.conversations / Math.max(usage.limit, 1)) * 100));

  const steps = [
    { done: Boolean(business.description || business.services), text: t("overview.step1"), to: "settings" },
    { done: data.documents.length > 0, text: t("overview.step2"), to: "knowledge" },
    { done: data.usage.total_conversations > 0, text: t("overview.step3"), to: "widget" },
  ];

  return (
    <>
      <h1>{t("overview.title")}</h1>
      <div className="stats">
        {stats.map((s) => (
          <Link key={s.label} to={s.to} className="card stat">
            <span className="value">{s.value}</span>
            <span className="label">{s.label}</span>
          </Link>
        ))}
      </div>

      <div className={`card usage ${usedPercent >= 100 ? "full" : usedPercent >= 80 ? "high" : ""}`}>
        <div className="usage-row">
          <span>{t("overview.usage")}</span>
          <strong dir="ltr">{usage.conversations} / {usage.limit}</strong>
        </div>
        <div className="meter"><span style={{ width: `${usedPercent}%` }} /></div>
        {business.features && (
          <p className="plan-line">
            {t("plan.current", t(`plan.${business.features.plan}`), business.features.price)}
            {business.features.trial && <> · {t("plan.trial", new Date(business.features.trial_ends_at + "Z").toLocaleDateString(lang === "he" ? "he-IL" : "en-GB"))}</>}
          </p>
        )}
        {usedPercent >= 100 && <p className="usage-note">{t("overview.usageFull")}</p>}
      </div>

      {steps.some((s) => !s.done) && (
        <div className="card">
          <h2>{t("overview.getStarted")}</h2>
          <ul className="steps">
            {steps.map((s) => (
              <li key={s.text} className={s.done ? "done" : ""}>
                <span className="check">{s.done ? "✓" : ""}</span>
                <Link to={s.to}>{s.text}</Link>
              </li>
            ))}
          </ul>
        </div>
      )}
    </>
  );
}
