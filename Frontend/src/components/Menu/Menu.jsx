import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import Logo from "../Logo/Logo";
import "./Menu.css";

export default function Menu() {
  const { business, logout } = useAuth();
  const navigate = useNavigate();

  function logoutAndLeave() {
    logout();
    navigate("/");
  }

  return (
    <nav className="Menu">
      <NavLink to="/" className="brand">
        <Logo size={34} />
        <span className="name">Nova</span>
      </NavLink>
      <div className="links">
        <NavLink to="/" end>Home</NavLink>
        {business ? (
          <>
            {/* A Nova admin has only the admin panel, not a business dashboard */}
            {business.is_admin ? <NavLink to="/admin">Admin</NavLink> : <NavLink to="/dashboard">Dashboard</NavLink>}
            <button className="logout" onClick={logoutAndLeave}>Log out</button>
          </>
        ) : (
          <>
            <NavLink to="/login">Log in</NavLink>
            <NavLink to="/register" className="cta">Get started</NavLink>
          </>
        )}
      </div>
    </nav>
  );
}
