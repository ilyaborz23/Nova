import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { usePreferences } from "../../context/PreferencesContext";
import Logo from "../Logo/Logo";
import "./Menu.css";

const LANGUAGES = [
  { code: "en", label: "EN" },
  { code: "he", label: "עב" },
];

export default function Menu() {
  const { business, logout } = useAuth();
  const { t, theme, toggleTheme, lang, setLang } = usePreferences();
  const navigate = useNavigate();
  // Inside the dashboard or the admin panel the site's pages only get in the way (the logo still leads home)
  const inside = /^\/(dashboard|admin)(\/|$)/.test(useLocation().pathname);

  function logoutAndLeave() {
    logout();
    navigate("/");
  }

  return (
    // A floating capsule: the logo, the pages in the middle, the account at the end.
    // It keeps one layout in both languages (only its texts change).
    <nav className="Menu" dir="ltr">
      <NavLink to="/" className="brand">
        <Logo size={30} />
        <span className="name">Nova</span>
      </NavLink>

      {/* The home page's sections (the logo leads home), read in the page's direction */}
      <div className="links" hidden={inside} dir={lang === "he" ? "rtl" : "ltr"}>
        <Link to="/#how" className="page">{t("menu.how")}</Link>
        <Link to="/#integrations" className="page">{t("menu.integrations")}</Link>
        <Link to="/#pricing" className="page">{t("menu.pricing")}</Link>
      </div>

      <div className="end">
        {/* Theme and language */}
        <div className="preferences">
          <button className="theme-toggle" onClick={toggleTheme}
                  title={theme === "dark" ? t("menu.toLight") : t("menu.toDark")}
                  aria-label={theme === "dark" ? t("menu.toLight") : t("menu.toDark")}>
            {theme === "dark" ? (
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
                   strokeLinecap="round" aria-hidden="true">
                <circle cx="12" cy="12" r="4.2" />
                <path d="M12 2.5v2M12 19.5v2M4.6 4.6 6 6M18 18l1.4 1.4M2.5 12h2M19.5 12h2M4.6 19.4 6 18M18 6l1.4-1.4" />
              </svg>
            ) : (
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
                   strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M20.5 14.2A8.5 8.5 0 1 1 9.8 3.5a7 7 0 0 0 10.7 10.7Z" />
              </svg>
            )}
          </button>
          <div className="lang-switch" role="group" aria-label={t("menu.language")}>
            {LANGUAGES.map((l) => (
              <button key={l.code} className={lang === l.code ? "on" : ""} aria-pressed={lang === l.code}
                      lang={l.code} onClick={() => setLang(l.code)}>
                {l.label}
              </button>
            ))}
          </div>
        </div>

        {business ? (
          <>
            <button className="logout" onClick={logoutAndLeave}>{t("menu.logout")}</button>
            {/* Outside it, the way back to one's own area (a Nova admin has only the admin panel) */}
            {!inside && (business.is_admin
              ? <NavLink to="/admin" className="cta">{t("menu.admin")}</NavLink>
              : <NavLink to="/dashboard" className="cta">{t("menu.dashboard")}</NavLink>)}
          </>
        ) : (
          <>
            <NavLink to="/login" className="login">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
                   strokeLinecap="round" aria-hidden="true">
                <circle cx="12" cy="8" r="4" />
                <path d="M4 21a8 8 0 0 1 16 0" />
              </svg>
              <span>{t("menu.login")}</span>
            </NavLink>
            <NavLink to="/register" className="cta">{t("menu.getStarted")}</NavLink>
          </>
        )}
      </div>
    </nav>
  );
}
