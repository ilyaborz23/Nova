import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { getErrorMessage } from "../../services/api";
import { businessService } from "../../services/businessService";

export default function Overview() {
  const { business } = useAuth();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      businessService.getBookings(),
      businessService.getLeads(),
      businessService.getConversations(),
      businessService.getDocuments(),
    ])
      .then(([bookings, leads, conversations, documents]) => setData({ bookings, leads, conversations, documents }))
      .catch((err) => setError(getErrorMessage(err)));
  }, []);

  if (error) return <div className="error">{error}</div>;
  if (!data) return <p className="muted">Loading…</p>;

  const stats = [
    { label: "New bookings", value: data.bookings.filter((b) => b.status === "new").length, to: "bookings" },
    { label: "Leads", value: data.leads.length, to: "leads" },
    { label: "Conversations", value: data.conversations.length, to: "conversations" },
    { label: "Documents", value: data.documents.length, to: "knowledge" },
  ];

  const steps = [
    { done: Boolean(business.description || business.services), text: "Describe your business and services", to: "settings" },
    { done: data.documents.length > 0, text: "Upload documents: price list, FAQ, policies", to: "knowledge" },
    { done: data.conversations.length > 0, text: "Try the chat and add it to your website", to: "widget" },
  ];

  return (
    <>
      <h1>Overview</h1>
      <div className="stats">
        {stats.map((s) => (
          <Link key={s.label} to={s.to} className="card stat">
            <span className="value">{s.value}</span>
            <span className="label">{s.label}</span>
          </Link>
        ))}
      </div>

      {steps.some((s) => !s.done) && (
        <div className="card">
          <h2>Get started</h2>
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
