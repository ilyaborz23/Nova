import { Link } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { usePreferences } from "../../context/PreferencesContext";
import { openAccessibilityMenu } from "../Accessibility/openMenu";
import Logo from "../Logo/Logo";
import { CONTACT_EMAIL, LEGAL_NAME } from "./contact";
import "./Footer.css";

const YEAR = new Date().getFullYear();

// The footer of Nova's public pages (home, accessibility, privacy, terms). Only links that lead somewhere.
export default function Footer() {
  const { t, theme, toggleTheme } = usePreferences();
  const { business } = useAuth();
  const dashboard = business?.is_admin ? "/admin" : "/dashboard";

  return (
    <footer className="Footer">
      <div className="footer-main">
        <div className="footer-brand">
          <Link to="/" className="footer-logo"><Logo size={30} /><span>Nova</span></Link>
          <p>{t("footer.tagline")}</p>
        </div>

        <nav aria-label={t("footer.product")}>
          <h2>{t("footer.product")}</h2>
          <Link to="/#how">{t("home.howTitle")}</Link>
          <Link to="/#integrations">{t("home.int.eyebrow")}</Link>
          <Link to="/#see">{t("home.seeTitle")}</Link>
          <Link to="/#pricing">{t("menu.pricing")}</Link>
          {business ? (
            <Link to={dashboard}>{t("home.toDashboard")}</Link>
          ) : (
            <>
              <Link to="/register">{t("footer.register")}</Link>
              <Link to="/login">{t("footer.login")}</Link>
            </>
          )}
        </nav>

        <nav aria-label={t("footer.contact")}>
          <h2>{t("footer.contact")}</h2>
          <a href={`mailto:${CONTACT_EMAIL}`} dir="ltr">{CONTACT_EMAIL}</a>
        </nav>

        <nav aria-label={t("footer.legal")}>
          <h2>{t("footer.legal")}</h2>
          <Link to="/privacy">{t("footer.privacy")}</Link>
          <Link to="/terms">{t("footer.terms")}</Link>
          <Link to="/accessibility">{t("a11y.statementTitle")}</Link>
        </nav>
      </div>

      <div className="footer-bottom">
        <span>© {YEAR} Nova (Novachat Israel) · {t("footer.runBy")} <bdi>{LEGAL_NAME}</bdi></span>
        {/* Only on the smallest phones, where the menu has no room for it */}
        <button type="button" className="link footer-theme" onClick={toggleTheme}>
          {theme === "dark" ? t("menu.toLight") : t("menu.toDark")}
        </button>
        <button type="button" className="link" onClick={openAccessibilityMenu}>{t("a11y.title")}</button>
      </div>
    </footer>
  );
}
