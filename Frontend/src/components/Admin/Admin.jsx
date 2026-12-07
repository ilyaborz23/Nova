import { useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { adminService } from "../../services/adminService";
import { getErrorMessage } from "../../services/api";
import { formatDate } from "../../services/businessService";
import "../Dashboard/Dashboard.css";
import "./Admin.css";

// The Nova platform admin: every business on the platform. Only for admins.
export default function Admin() {
  const { business, isChecking } = useAuth();
  const [stats, setStats] = useState(null);
  const [businesses, setBusinesses] = useState(null);
  const [search, setSearch] = useState("");
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState("");

  const isAdmin = Boolean(business?.is_admin);

  function load() {
    Promise.all([adminService.getStats(), adminService.getBusinesses()])
      .then(([s, b]) => {
        setStats(s);
        setBusinesses(b);
      })
      .catch((err) => setError(getErrorMessage(err)));
  }

  useEffect(() => {
    if (isAdmin) load();
  }, [isAdmin]);

  if (isChecking) return <div className="Dashboard loading">Loading…</div>;
  if (!business) return <Navigate to="/login" />;
  if (!isAdmin) return <Navigate to="/dashboard" />;

  async function toggleActive(b) {
    const action = b.is_active ? "Block" : "Unblock";
    if (b.is_active && !confirm(`Block "${b.name}"? Its chat stops working and the owner cannot log in.`)) return;
    setBusyId(b.id);
    setError("");
    try {
      await adminService.setActive(b.id, !b.is_active);
      load();
    } catch (err) {
      setError(`${action}: ${getErrorMessage(err)}`);
    } finally {
      setBusyId(null);
    }
  }

  async function remove(b) {
    const answer = prompt(
      `Delete "${b.name}" with ALL its data (chats, leads, bookings, documents) and its owner ${b.owner_email}?\n` +
      `This cannot be undone. Type the business name to confirm:`
    );
    if (answer === null) return;
    if (answer.trim() !== b.name) {
      setError("The name did not match, nothing was deleted.");
      return;
    }
    setBusyId(b.id);
    setError("");
    try {
      await adminService.deleteBusiness(b.id);
      load();
    } catch (err) {
      setError(`Delete: ${getErrorMessage(err)}`);
    } finally {
      setBusyId(null);
    }
  }

  const query = search.trim().toLowerCase();
  const shown = (businesses || []).filter(
    (b) => !query || [b.name, b.slug, b.owner_email].some((v) => v.toLowerCase().includes(query))
  );

  const cards = stats && [
    { label: "Businesses", value: stats.businesses, sub: `+${stats.businesses_7d} this week · ${stats.blocked} blocked` },
    { label: "Conversations", value: stats.conversations, sub: `+${stats.conversations_7d} this week` },
    { label: "Customer messages", value: stats.customer_messages, sub: `+${stats.customer_messages_7d} this week` },
    { label: "Leads", value: stats.leads },
    { label: "Bookings", value: stats.bookings },
    { label: "Documents", value: stats.documents },
  ];

  return (
    <div className="Dashboard admin">
      <section className="content">
        <h1>Nova admin</h1>
        <p className="muted">Every business on the platform. Only Nova admins see this page.</p>
        {error && <div className="error">{error}</div>}

        {!stats ? (
          !error && <p className="muted">Loading…</p>
        ) : (
          <>
            <div className="stats">
              {cards.map((c) => (
                <div key={c.label} className="card stat">
                  <span className="value">{c.value}</span>
                  <span className="label">{c.label}</span>
                  {c.sub && <small className="sub">{c.sub}</small>}
                </div>
              ))}
            </div>

            <div className="admin-toolbar">
              <h2>Businesses</h2>
              <input
                type="search"
                placeholder="Search by name, address or email"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>

            {shown.length === 0 ? (
              <div className="card empty">No businesses found.</div>
            ) : (
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Business</th><th>Owner</th><th>Joined</th><th>Chats</th><th>Messages</th>
                      <th>Leads</th><th>Bookings</th><th>Docs</th><th>Last activity</th><th>Status</th><th />
                    </tr>
                  </thead>
                  <tbody>
                    {shown.map((b) => (
                      <tr key={b.id} className={b.is_active ? "" : "blocked"}>
                        <td>
                          <strong>{b.name}</strong>
                          <br />
                          <a href={`/chat/${b.slug}`} target="_blank" rel="noreferrer">/chat/{b.slug}</a>
                        </td>
                        <td>{b.owner_email}{b.is_admin ? <span className="badge admin-badge">admin</span> : null}</td>
                        <td>{formatDate(b.created_at)}</td>
                        <td>{b.conversations}</td>
                        <td>{b.customer_messages}</td>
                        <td>{b.leads}</td>
                        <td>{b.bookings}</td>
                        <td>{b.documents}</td>
                        <td>{b.last_activity ? formatDate(b.last_activity) : "—"}</td>
                        <td>
                          <span className={`badge ${b.is_active ? "active" : "off"}`}>
                            {b.is_active ? "Active" : "Blocked"}
                          </span>
                        </td>
                        <td className="actions">
                          {!b.is_admin && (
                            <>
                              <button className="secondary" disabled={busyId === b.id} onClick={() => toggleActive(b)}>
                                {b.is_active ? "Block" : "Unblock"}
                              </button>
                              <button className="secondary danger" disabled={busyId === b.id} onClick={() => remove(b)}>
                                Delete
                              </button>
                            </>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}
      </section>
    </div>
  );
}
