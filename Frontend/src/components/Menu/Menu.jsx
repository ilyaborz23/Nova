import { NavLink } from "react-router-dom";
import Logo from "../Logo/Logo";
import "./Menu.css";

export default function Menu() {
  return (
    <nav className="Menu">
      <NavLink to="/" className="brand">
        <Logo size={34} />
        <span className="name">Nova</span>
      </NavLink>
      <div className="links">
        <NavLink to="/" end>Home</NavLink>
        <NavLink to="/about">About</NavLink>
      </div>
    </nav>
  );
}
