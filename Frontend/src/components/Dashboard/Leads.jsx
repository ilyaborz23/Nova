import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { usePreferences } from "../../context/PreferencesContext";
import { getErrorMessage } from "../../services/api";
import { businessService, formatDate } from "../../services/businessService";

export default function Leads() {
  const { t } = usePreferences();
  const [leads, setLeads] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    businessService.getLeads().then(setLeads).catch((err) => setError(getErrorMessage(err)));
  }, []);

  return (
    <>
      <h1>{t("leads.title")}</h1>
      <p className="muted">{t("leads.intro")}</p>

      {error && <div className="error">{error}</div>}
      {leads === null ? (
        !error && <p className="muted">{t("dash.loading")}</p>
      ) : leads.length === 0 ? (
        <div className="card empty">{t("leads.empty")}</div>
      ) : (
        <table className="cards">
          <thead>
            <tr>
              <th>{t("leads.name")}</th><th>{t("leads.phone")}</th><th>{t("leads.request")}</th>
              <th>{t("leads.date")}</th><th />
            </tr>
          </thead>
          <tbody>
            {leads.map((l) => (
              <tr key={l.id}>
                <td className="title">{l.name}</td>
                <td data-label={t("leads.phone")}><a href={`tel:${l.phone}`} dir="ltr">{l.phone}</a></td>
                <td data-label={t("leads.request")}>{l.note}</td>
                <td data-label={t("leads.date")}>{formatDate(l.created_at)}</td>
                <td className="actions">
                  {l.conversation_id && <Link to={`/dashboard/conversations?open=${l.conversation_id}`}>{t("dash.chat")}</Link>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
