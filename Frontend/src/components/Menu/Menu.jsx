import { Link, NavLink, useNavigate } from "react-router-dom";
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

  function logoutAndLeave() {
    logout();
    navigate("/");
  }

  return (
    // The bar keeps one layout in both languages (only its texts change)
    <nav className="Menu" dir="ltr">
      <div className="start">
        <NavLink to="/" className="brand">
          <Logo size={34} />
          <span className="name">Nova</span>
        </NavLink>

        {/* Theme and language: top left, next to the logo */}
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
      </div>

      <div className="links">
        <NavLink to="/" end>{t("menu.home")}</NavLink>
        <Link to="/#pricing">{t("menu.pricing")}</Link>
        {business ? (
          <>
            {/* A Nova admin has only the admin panel, not a business dashboard */}
            {business.is_admin
              ? <NavLink to="/admin">{t("menu.admin")}</NavLink>
              : <NavLink to="/dashboard">{t("menu.dashboard")}</NavLink>}
            <button className="logout" onClick={logoutAndLeave}>{t("menu.logout")}</button>
          </>
        ) : (
          <>
            <NavLink to="/login">{t("menu.login")}</NavLink>
            <NavLink to="/register" className="cta">{t("menu.getStarted")}</NavLink>
          </>
        )}
      </div>
    </nav>
  );
}
