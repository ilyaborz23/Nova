import { Navigate, NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import "./Dashboard.css";

const sections = [
  { to: "/dashboard", label: "Overview", end: true },
  { to: "/dashboard/bookings", label: "Bookings" },
  { to: "/dashboard/leads", label: "Leads" },
  { to: "/dashboard/conversations", label: "Conversations" },
  { to: "/dashboard/knowledge", label: "Knowledge base" },
  { to: "/dashboard/settings", label: "Business settings" },
  { to: "/dashboard/widget", label: "Add to your site" },
];

// The owner's area: a side menu and the chosen section. Only for logged-in owners.
export default function Dashboard() {
  const { business, isChecking } = useAuth();

  if (isChecking) return <div className="Dashboard loading">Loading…</div>;
  if (!business) return <Navigate to="/login" />;
  if (business.is_admin) return <Navigate to="/admin" />; // admins have the admin panel instead

  return (
    <div className="Dashboard">
      <aside>
        <div className="business-name">{business.name}</div>
        <nav>
          {sections.map((s) => (
            <NavLink key={s.to} to={s.to} end={s.end}>{s.label}</NavLink>
          ))}
        </nav>
      </aside>
      <section className="content">
        <Outlet />
      </section>
    </div>
  );
}
