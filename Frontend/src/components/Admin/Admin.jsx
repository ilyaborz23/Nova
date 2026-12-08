import { useCallback, useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { adminService } from "../../services/adminService";
import { getErrorMessage } from "../../services/api";
import { formatDate } from "../../services/businessService";
import BusinessDrawer from "./BusinessDrawer";
import { ActivityChart, Sparkline } from "./charts";
import "../Dashboard/Dashboard.css";
import "./Admin.css";

const sum = (list) => list.reduce((a, b) => a + b, 0);

// This week vs the week before, from the daily series
function weekDelta(series) {
  const now = sum(series.slice(-7));
  const before = sum(series.slice(-14, -7));
  return { now, before, diff: now - before };
}

function Delta({ series }) {
  const { now, before, diff } = weekDelta(series);
  if (diff === 0) return <span className="delta flat">— same as last week</span>;
  const up = diff > 0;
  const text = before > 0 ? `${Math.round((Math.abs(diff) / before) * 100)}%` : `${Math.abs(diff)}`;
  return (
    <span className={`delta ${up ? "up" : "down"}`} title={`${now} this week, ${before} the week before`}>
      {up ? "▲" : "▼"} {text} vs last week
    </span>
  );
}

// The Nova platform admin: every business on the platform. Only for admins.
export default function Admin() {
  const { business, isChecking } = useAuth();
  const [stats, setStats] = useState(null);
  const [activity, setActivity] = useState(null);
  const [businesses, setBusinesses] = useState(null);
  const [search, setSearch] = useState("");
  const [openId, setOpenId] = useState(null);
  const [drawerVersion, setDrawerVersion] = useState(0);
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState("");

  const isAdmin = Boolean(business?.is_admin);

  const load = useCallback(() => {
    Promise.all([adminService.getStats(), adminService.getActivity(30), adminService.getBusinesses()])
      .then(([s, a, b]) => {
        setStats(s);
        setActivity(a);
        setBusinesses(b);
      })
      .catch((err) => setError(getErrorMessage(err)));
  }, []);

  useEffect(() => {
    if (isAdmin) load();
  }, [isAdmin, load]);

  const closeDrawer = useCallback(() => setOpenId(null), []);

  if (isChecking) return <div className="Dashboard loading">Loading…</div>;
  if (!business) return <Navigate to="/login" />;
  if (!isAdmin) return <Navigate to="/dashboard" />;

  async function toggleActive(b) {
    if (b.is_active && !confirm(`Block "${b.name}"? Its chat stops working and the owner cannot log in.`)) return;
    setBusyId(b.id);
    setError("");
    try {
      await adminService.setActive(b.id, !b.is_active);
      load();
      setDrawerVersion((v) => v + 1);
    } catch (err) {
      setError(getErrorMessage(err));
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
      setOpenId(null);
      load();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusyId(null);
    }
  }

  const query = search.trim().toLowerCase();
  const shown = (businesses || []).filter(
    (b) => !query || [b.name, b.slug, b.owner_email].some((v) => v.toLowerCase().includes(query))
  );

  const tiles = stats && activity && [
    { label: "Businesses", value: stats.businesses, series: activity.businesses,
      note: stats.blocked ? `${stats.blocked} blocked` : null },
    { label: "Conversations", value: stats.conversations, series: activity.conversations },
    { label: "Customer messages", value: stats.customer_messages, series: activity.messages },
    { label: "Leads", value: stats.leads, series: activity.leads },
    { label: "Bookings", value: stats.bookings, series: activity.bookings },
  ];

  return (
    <div className="Dashboard admin" dir="ltr" lang="en">
      <section className="content">
        <div className="admin-title">
          <div>
            <h1>Nova admin</h1>
            <p className="muted">The whole platform at a glance. Only Nova admins see this page.</p>
          </div>
          <button className="secondary" onClick={load}>↻ Refresh</button>
        </div>
        {error && <div className="error">{error}</div>}

        {!tiles ? (
          !error && <p className="muted">Loading…</p>
        ) : (
          <>
            <div className="stats tiles">
              {tiles.map((t) => (
                <div key={t.label} className="card stat tile">
                  <span className="label">{t.label}</span>
                  <div className="tile-row">
                    <span className="value">{t.value.toLocaleString()}</span>
                    <Sparkline values={t.series.slice(-14)} />
                  </div>
                  <Delta series={t.series} />
                  {t.note && <small className="note">{t.note}</small>}
                </div>
              ))}
            </div>

            <ActivityChart activity={activity} />

            <div className="admin-toolbar">
              <h2>Businesses <span className="muted count">{businesses.length}</span></h2>
              <input
                type="search"
                placeholder="Search by name or email"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>

            {shown.length === 0 ? (
              <div className="card empty">No businesses found.</div>
            ) : (
              <div className="table-scroll">
                <table className="businesses">
                  <thead>
                    <tr>
                      <th>Business</th><th>Owner</th><th>Joined</th><th className="num">Chats</th>
                      <th className="num">Messages</th><th className="num">Leads</th><th className="num">Bookings</th>
                      <th className="num">Docs</th><th>Last activity</th><th>Status</th><th />
                    </tr>
                  </thead>
                  <tbody>
                    {shown.map((b) => (
                      <tr key={b.id} className={`clickable ${b.is_active ? "" : "blocked"}`}
                          onClick={() => setOpenId(b.id)} title="Open details">
                        <td>
                          <button className="name-button" onClick={(e) => { e.stopPropagation(); setOpenId(b.id); }}>
                            {b.name}
                          </button>
                        </td>
                        <td>{b.owner_email}{b.is_admin ? <span className="badge admin-badge">admin</span> : null}</td>
                        <td>{formatDate(b.created_at)}</td>
                        <td className="num">{b.conversations}</td>
                        <td className="num">{b.customer_messages}</td>
                        <td className="num">{b.leads}</td>
                        <td className="num">{b.bookings}</td>
                        <td className="num">{b.documents}</td>
                        <td>{b.last_activity ? formatDate(b.last_activity) : "—"}</td>
                        <td>
                          <span className={`badge ${b.is_active ? "active" : "off"}`}>
                            {b.is_active ? "● Active" : "■ Blocked"}
                          </span>
                        </td>
                        <td className="actions" onClick={(e) => e.stopPropagation()}>
                          {!b.is_admin && (
                            <div className="row-buttons">
                              <button className="secondary" disabled={busyId === b.id} onClick={() => toggleActive(b)}>
                                {b.is_active ? "Block" : "Unblock"}
                              </button>
                              <button className="secondary danger" disabled={busyId === b.id} onClick={() => remove(b)}>
                                Delete
                              </button>
                            </div>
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

      {openId !== null && (
        <BusinessDrawer
          key={`${openId}-${drawerVersion}`}
          businessId={openId}
          onClose={closeDrawer}
          onToggleActive={toggleActive}
          onDelete={remove}
          busy={busyId === openId}
        />
      )}
    </div>
  );
}
