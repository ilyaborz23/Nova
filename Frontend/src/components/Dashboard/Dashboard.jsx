import { Navigate, NavLink, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { usePreferences } from "../../context/PreferencesContext";
import "./Dashboard.css";

const sections = [
  { to: "/dashboard", label: "dash.nav.overview", end: true },
  { to: "/dashboard/bookings", label: "dash.nav.bookings" },
  { to: "/dashboard/leads", label: "dash.nav.leads" },
  { to: "/dashboard/conversations", label: "dash.nav.conversations" },
  { to: "/dashboard/products", label: "dash.nav.products" },
  { to: "/dashboard/knowledge", label: "dash.nav.knowledge" },
  { to: "/dashboard/settings", label: "dash.nav.settings" },
  { to: "/dashboard/integrations", label: "dash.nav.integrations" },
  { to: "/dashboard/widget", label: "dash.nav.widget" },
];

// The owner's area: a strip of sections under the top bar, and the chosen section. Only for logged-in owners.
export default function Dashboard() {
  const { business, isChecking } = useAuth();
  const { t } = usePreferences();
  const { pathname } = useLocation();

  if (isChecking) return <div className="Dashboard loading">{t("dash.loading")}</div>;
  if (!business) return <Navigate to="/login" />;
  if (business.is_admin) return <Navigate to="/admin" />; // admins have the admin panel instead

  return (
    <div className="Dashboard">
      <div className="sections">
        {/* Like the top bar: the same order and side in every language (only the texts change) */}
        <nav aria-label={business.name} dir="ltr">
          {sections.map((s) => (
            <NavLink key={s.to} to={s.to} end={s.end}>{t(s.label)}</NavLink>
          ))}
        </nav>
      </div>
      {/* The inbox fills the whole area (three columns that scroll by themselves) */}
      <section className={pathname.startsWith("/dashboard/conversations") ? "content inbox-page" : "content"}>
        <Outlet />
      </section>
    </div>
  );
}
