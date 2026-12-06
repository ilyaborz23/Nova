import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getErrorMessage } from "../../services/api";
import { businessService, formatDate } from "../../services/businessService";

export default function Leads() {
  const [leads, setLeads] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    businessService.getLeads().then(setLeads).catch((err) => setError(getErrorMessage(err)));
  }, []);

  return (
    <>
      <h1>Leads</h1>
      <p className="muted">Customers who left their phone number in the chat and are waiting for your call.</p>

      {error && <div className="error">{error}</div>}
      {leads === null ? (
        !error && <p className="muted">Loading…</p>
      ) : leads.length === 0 ? (
        <div className="card empty">No leads yet.</div>
      ) : (
        <table>
          <thead>
            <tr><th>Name</th><th>Phone</th><th>Request</th><th>Date</th><th /></tr>
          </thead>
          <tbody>
            {leads.map((l) => (
              <tr key={l.id}>
                <td>{l.name}</td>
                <td><a href={`tel:${l.phone}`}>{l.phone}</a></td>
                <td>{l.note}</td>
                <td>{formatDate(l.created_at)}</td>
                <td className="actions">
                  {l.conversation_id && <Link to={`/dashboard/conversations?open=${l.conversation_id}`}>Chat</Link>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
