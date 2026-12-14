import { useState } from "react";
import { Link } from "react-router-dom";
import { usePreferences } from "../../context/PreferencesContext";
import { CONTACT_EMAIL } from "../Footer/contact";

// The plans, as Backend/utils/plans.py has them (ILS a month, without VAT). Paid for a year: 2 months free.
const PLANS = [
  { key: "social", price: 199, chats: 300, trial: true, lines: ["channels", "answers", "noSite"] },
  { key: "start", price: 249, chats: 300, trial: true, plus: "social", lines: ["siteChat", "learns"] },
  { key: "business", price: 449, chats: 1000, trial: false, plus: "start", popular: true, lines: ["busy"] },
  { key: "shop", price: 749, chats: 3000, trial: false, plus: "business", lines: ["products", "import", "currency"] },
];
const yearly = (price) => Math.round((price * 10) / 12);

// The pricing section of the home page: four plans, a month / a year switch, what every plan has
export default function Pricing() {
  const { t, lang } = usePreferences();
  const [year, setYear] = useState(false);
  const number = (n) => n.toLocaleString(lang === "he" ? "he-IL" : "en-US");

  return (
    <section className="pricing" id="pricing">
      <h2 className="eyebrow">{t("price.eyebrow")}</h2>
      <p className="pricing-title">{t("price.title")}</p>

      <div className="period" role="radiogroup" aria-label={t("price.period")}>
        <button type="button" role="radio" aria-checked={!year} className={!year ? "on" : ""} onClick={() => setYear(false)}>
          {t("price.monthly")}
        </button>
        <button type="button" role="radio" aria-checked={year} className={year ? "on" : ""} onClick={() => setYear(true)}>
          {t("price.yearly")} <span className="save">{t("price.save")}</span>
        </button>
      </div>

      <div className="plans">
        {PLANS.map((p) => (
          <article key={p.key} className={`plan ${p.popular ? "popular" : ""}`}>
            <h3>{t(`plan.${p.key}`)}</h3>
            <p className="plan-for">{t(`price.for.${p.key}`)}</p>
            <div className="plan-price">
              <b>{number(year ? yearly(p.price) : p.price)} ₪</b>
              <span>{t("price.perMonth")}</span>
            </div>
            {/* the same height in both periods, so the cards do not jump */}
            <small className="plan-billing">{year ? t("price.billedYearly", number(p.price * 10)) : "\u00a0"}</small>
            <ul>
              {p.plus && <li className="plus">{t("price.plus", t(`plan.${p.plus}`))}</li>}
              <li><b>{t("price.chats", number(p.chats))}</b></li>
              {p.lines.map((line) => (
                <li key={line}>
                  {t(`price.f.${line}`)}
                  {line === "channels" && <em>{t("price.soon")}</em>}
                </li>
              ))}
            </ul>
            {p.trial ? (
              <Link className={p.popular ? "primary" : "secondary"} to={`/register?plan=${p.key}`}>{t("price.try")}</Link>
            ) : (
              <a className={p.popular ? "primary" : "secondary"}
                 href={`mailto:${CONTACT_EMAIL}?subject=${encodeURIComponent(`Nova - ${t(`plan.${p.key}`)}`)}`}>
                {t("price.contact")}
              </a>
            )}
          </article>
        ))}
      </div>

      <div className="everywhere">
        <h3>{t("price.allTitle")}</h3>
        <ul>
          {t("price.all").map((item) => <li key={item}>✓ {item}</li>)}
        </ul>
        <p className="muted">{t("price.note")}</p>
      </div>
    </section>
  );
}
