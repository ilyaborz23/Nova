import { Link } from "react-router-dom";
import { usePreferences } from "../../context/PreferencesContext";
import Logo from "../Logo/Logo";
import ChatPreview from "./ChatPreview";
import "./About.css";

export default function About() {
  const { t } = usePreferences();
  const steps = [1, 2, 3, 4].map((n) => ({ title: t(`home.step${n}.title`), text: t(`home.step${n}.text`) }));

  return (
    <div className="About">
      <div className="container">
        <header className="hero">
          <Logo size={96} animated className="sparkle" />
          <h1>Nova</h1>
          <p>{t("home.lead")}</p>
          <div className="cta">
            <Link className="primary" to="/register">{t("home.create")}</Link>
            <Link className="secondary" to="/login">{t("home.login")}</Link>
          </div>
        </header>

        <section>
          <h2>{t("home.seeTitle")}</h2>
          <ChatPreview />
        </section>

        <section>
          <h2>{t("home.howTitle")}</h2>
          <div className="steps">
            {steps.map((s, i) => (
              <div className="card step" key={s.title}>
                <span className="number">{i + 1}</span>
                <h3>{s.title}</h3>
                <p>{s.text}</p>
              </div>
            ))}
          </div>
        </section>

      </div>
    </div>
  );
}
