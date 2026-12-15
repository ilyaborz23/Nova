import { useEffect, useState } from "react";
import { Navigate, NavLink, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { usePreferences } from "../../context/PreferencesContext";
import { businessService } from "../../services/businessService";
import "./Dashboard.css";

// Simple line icons (24x24), one per section
const ICONS = {
  overview: "M4 13h6V4H4zM14 20h6v-9h-6zM4 20h6v-4H4zM14 4v4h6V4z",
  conversations: "M4 5h16v11H8l-4 4z",
  leads: "M16 19v-1a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v1M9.5 10a3 3 0 1 0 0-6 3 3 0 0 0 0 6M17 8v6M20 11h-6",
  bookings: "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4",
  knowledge: "M5 4h10l4 4v12H5zM14 4v5h5M8 13h8M8 17h5",
  products: "M5 8h14l-1 12H6zM9 8V6a3 3 0 0 1 6 0v2",
  settings: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6M19 12a7 7 0 0 0-.1-1.2l2-1.6-2-3.4-2.4 1a7 7 0 0 0-2-1.2L14 3h-4l-.5 2.6a7 7 0 0 0-2 1.2l-2.4-1-2 3.4 2 1.6a7 7 0 0 0 0 2.4l-2 1.6 2 3.4 2.4-1a7 7 0 0 0 2 1.2L10 21h4l.5-2.6a7 7 0 0 0 2-1.2l2.4 1 2-3.4-2-1.6c.1-.4.1-.8.1-1.2",
  widget: "M8 9l-4 3 4 3M16 9l4 3-4 3M13.5 6l-3 12",
  integrations: "M9 7V3M15 7V3M6 7h12v4a6 6 0 0 1-12 0zM12 17v4",
};

// The sections in groups, like a side menu of an app
const GROUPS = [
  { title: null, items: [
    { key: "overview", to: "/dashboard", end: true },
    { key: "conversations", to: "/dashboard/conversations" },
    { key: "leads", to: "/dashboard/leads" },
    { key: "bookings", to: "/dashboard/bookings" },
  ] },
  { title: "dash.group.assistant", items: [
    { key: "knowledge", to: "/dashboard/knowledge" },
    { key: "products", to: "/dashboard/products" },
    { key: "settings", to: "/dashboard/settings" },
  ] },
  { title: "dash.group.setup", items: [
    { key: "widget", to: "/dashboard/widget" },
    { key: "integrations", to: "/dashboard/integrations" },
  ] },
];
const WAITING_REFRESH = 30000;

// The owner's area: a side menu (on the right in Hebrew) and the chosen section. Only for logged-in owners.
export default function Dashboard() {
  const { business, isChecking } = useAuth();
  const { t } = usePreferences();
  const { pathname } = useLocation();
  const [waiting, setWaiting] = useState(0);
  const owner = Boolean(business && !business.is_admin);

  // Chats where a customer waits for a person: a red number next to "Conversations"
  useEffect(() => {
    if (!owner) return;
    const load = () => businessService.getConversationCounts().then((c) => setWaiting(c.waiting)).catch(() => {});
    load();
    const every = setInterval(load, WAITING_REFRESH);
    return () => clearInterval(every);
  }, [owner, pathname]);

  // On a phone the menu is a strip scrolled sideways: keep the open section in sight
  useEffect(() => {
    document.querySelector(".side-menu a.active")?.scrollIntoView({ block: "nearest", inline: "center" });
  }, [owner, pathname]);

  if (isChecking) return <div className="Dashboard loading">{t("dash.loading")}</div>;
  if (!business) return <Navigate to="/login" />;
  if (business.is_admin) return <Navigate to="/admin" />; // admins have the admin panel instead

  return (
    <div className="Dashboard">
      <aside className="side-menu">
        <div className="side-business">
          <span className="side-logo">{business.name.trim().charAt(0).toUpperCase()}</span>
          <b>{business.name}</b>
        </div>
        <nav aria-label={business.name}>
          {GROUPS.map((group, i) => (
            <div key={i} className="side-group">
              {group.title && <span className="side-title">{t(group.title)}</span>}
              {group.items.map((s) => (
                <NavLink key={s.to} to={s.to} end={s.end}>
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
                       strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d={ICONS[s.key]} />
                  </svg>
                  <span>{t(`dash.nav.${s.key}`)}</span>
                  {s.key === "conversations" && waiting > 0 && <b className="side-count">{waiting}</b>}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
      </aside>
      {/* The inbox fills the whole area (three columns that scroll by themselves) */}
      <section className={pathname.startsWith("/dashboard/conversations") ? "content inbox-page" : "content"}>
        <Outlet />
      </section>
    </div>
  );
}
