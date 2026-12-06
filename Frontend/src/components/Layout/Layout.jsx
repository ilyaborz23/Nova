import { Outlet } from "react-router-dom";
import Menu from "../Menu/Menu";
import "./Layout.css";

export default function Layout() {
  return (
    <div className="Layout">
      <header>
        <Menu />
      </header>
      <main>
        <Outlet />
      </main>
    </div>
  );
}
