import { useEffect } from "react";
import { Outlet } from "react-router-dom";
import { usePreferences } from "../../context/PreferencesContext";
import Menu from "../Menu/Menu";
import NovaSiteChat from "./NovaSiteChat";
import AccessibilityMenu from "../Accessibility/AccessibilityMenu";
import "./Layout.css";

export default function Layout() {
  const { t } = usePreferences();
  const title = t("site.title");

  // The tab's title in the visitor's language (index.html has the Hebrew one)
  useEffect(() => {
    document.title = title;
  }, [title]);

  return (
    <div className="Layout">
      <header>
        <Menu />
      </header>
      <main>
        <Outlet />
      </main>
      <NovaSiteChat />
      <AccessibilityMenu />
    </div>
  );
}
