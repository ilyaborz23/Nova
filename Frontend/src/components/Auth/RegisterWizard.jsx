import { useEffect, useState } from "react";
import { Link, Navigate, useSearchParams } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { usePreferences } from "../../context/PreferencesContext";
import { getErrorMessage } from "../../services/api";
import { businessService } from "../../services/businessService";
import Logo from "../Logo/Logo";
import { RecoveryCodesStep, SetupStep } from "./TwoFactor";
import "./Auth.css";
import "./RegisterWizard.css";

const STEPS = ["wiz.step.site", "wiz.step.account", "wiz.step.services", "wiz.step.done"];

// Sign-up in 4 steps: the website address -> the account -> Nova learns the site and the owner checks
// the services -> done. A new owner gets a working assistant without typing their whole business in.
export default function RegisterWizard() {
  const { business } = useAuth();
  const { t } = usePreferences();
  const [step, setStep] = useState(0);
  const [searchParams] = useSearchParams();
  // The home page's "build my assistant" field sends the address here: /register?url=bella.co.il
  const [site, setSite] = useState(() => ({ url: searchParams.get("url") || "", goal: "", none: false }));
  // The pricing section's "try it free" sends the plan: /register?plan=social
  const plan = ["social", "start"].includes(searchParams.get("plan")) ? searchParams.get("plan") : null;

  // Already logged in and just opened /register: nothing to sign up for
  if (business && step === 0) return <Navigate to={business.is_admin ? "/admin" : "/dashboard"} replace />;

  return (
    <div className="Auth Wizard">
      <div className="card wizard-card">
        <ol className="wizard-steps">
          {STEPS.map((key, i) => (
            <li key={key} className={i === step ? "current" : i < step ? "done" : ""}>
              <span className="num">{i < step ? "✓" : i + 1}</span>
              {t(key)}
            </li>
          ))}
        </ol>

        {step === 0 && <SiteStep site={site} onNext={(s) => { setSite(s); setStep(1); }} />}
        {step === 1 && <AccountStep site={site} plan={plan} onBack={() => setStep(0)} onDone={() => setStep(2)} />}
        {step === 2 && <ServicesStep site={site} onDone={() => setStep(3)} />}
        {step === 3 && <DoneStep />}
      </div>
    </div>
  );
}

function SiteStep({ site, onNext }) {
  const { t, lang } = usePreferences();
  const [form, setForm] = useState(site);
  // Nova's quick look at the site: { status: idle | loading | done | error, data, error }
  const [look, setLook] = useState(site.preview ? { status: "done", data: site.preview } : { status: "idle" });

  async function submit(e) {
    e.preventDefault();
    if (look.status === "done" || look.status === "error") {
      onNext({ ...form, none: false, preview: look.data || null });
      return;
    }
    setLook({ status: "loading" });
    try {
      setLook({ status: "done", data: await businessService.sitePreview(form.url, lang) });
    } catch (err) {
      setLook({ status: "error", error: getErrorMessage(err) });
    }
  }

  const button = { idle: t("wiz.site.check"), loading: t("wiz.site.checking"), done: t("wiz.next"), error: t("wiz.next") };

  return (
    <form className="wizard-body" onSubmit={submit}>
      <Logo size={44} className="logo" />
      <h1>{t("wiz.site.title")}</h1>
      <p className="lead">{t("wiz.site.lead")}</p>

      <label>
        {t("wiz.site.url")}
        <input dir="ltr" value={form.url} required
               onChange={(e) => { setForm({ ...form, url: e.target.value }); setLook({ status: "idle" }); }}
               maxLength={500} placeholder="example.co.il" autoFocus inputMode="url" />
        <small>{t("wiz.site.urlHint")}</small>
      </label>

      <label>
        {t("wiz.site.goal")}
        <textarea dir="auto" rows={3} maxLength={500} value={form.goal}
                  onChange={(e) => setForm({ ...form, goal: e.target.value })} placeholder={t("wiz.site.goalPh")} />
        <small className="counter">{form.goal.length}/500 · {t("wiz.site.goalHint")}</small>
      </label>

      {look.status === "done" && <SitePreview data={look.data} />}
      {look.status === "error" && <div className="note">{t("wiz.preview.failed")} {look.error}</div>}

      <button className="primary" disabled={look.status === "loading"}>{button[look.status]}</button>
      <button type="button" className="link" onClick={() => onNext({ url: "", goal: form.goal, none: true })}>
        {t("wiz.site.noSite")}
      </button>
      <p className="switch">{t("auth.haveAccount")} <Link to="/login">{t("auth.toLogin")}</Link></p>
    </form>
  );
}

// What Nova understood from the site, and what the assistant will do there
function SitePreview({ data }) {
  const { t } = usePreferences();
  const more = data.offers_total - data.offers.length;
  const sells = data.sells_online || data.kind === "products";
  const asks = data.kind === "products" ? "wiz.preview.askProducts" : data.kind === "both" ? "wiz.preview.askBoth" : "wiz.preview.askServices";
  const jobs = [asks, data.bookings && "wiz.preview.book", sells && "wiz.preview.cart", "wiz.preview.leads"].filter(Boolean);
  return (
    <div className="site-preview" aria-live="polite">
      <strong className="preview-title">✓ {t("wiz.preview.title")}</strong>
      <p dir="auto">{data.name && <b>{data.name}</b>}{data.name && data.summary && " · "}{data.summary}</p>
      {data.offers.length > 0 && (
        <div>
          <small>{t("wiz.preview.offers")}</small>
          <ul className="offers">
            {data.offers.map((o) => <li key={o} dir="auto">{o}</li>)}
            {more > 0 && <li className="more">{t("wiz.preview.more", more)}</li>}
          </ul>
        </div>
      )}
      <div>
        <small>{t("wiz.preview.will")}</small>
        <ul className="jobs">{jobs.map((key) => <li key={key}>{t(key)}</li>)}</ul>
      </div>
      <small className="muted">{t("wiz.preview.notRight")}</small>
    </div>
  );
}

function AccountStep({ site, plan, onBack, onDone }) {
  const { login } = useAuth();
  const { t } = usePreferences();
  const [form, setForm] = useState({ businessName: site.preview?.name || "", email: "", password: "" });
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  // After the account is created, two-factor login is set up before going on: { mfaToken } -> { session }
  const [twoFactor, setTwoFactor] = useState(null);

  function change(e) {
    setForm({ ...form, [e.target.name]: e.target.value });
  }

  async function submit(e) {
    e.preventDefault();
    setError("");
    setIsLoading(true);
    try {
      const data = await businessService.register(form.email, form.password, form.businessName, plan);
      setTwoFactor({ mfaToken: data.mfa_token });
    } catch (err) {
      setError(getErrorMessage(err));
      setIsLoading(false);
    }
  }

  if (twoFactor?.session) {
    return (
      <RecoveryCodesStep className="wizard-body two-factor" codes={twoFactor.session.recovery_codes}
                         onContinue={() => { login(twoFactor.session); onDone(); }} />
    );
  }
  if (twoFactor) {
    return (
      <SetupStep className="wizard-body two-factor" mfaToken={twoFactor.mfaToken}
                 onDone={(session) => setTwoFactor({ session })} />
    );
  }

  return (
    <form className="wizard-body" onSubmit={submit}>
      <h1>{t("wiz.account.title")}</h1>
      <p className="lead">{t("wiz.account.lead")}</p>
      <label>
        {t("auth.businessName")}
        <input name="businessName" value={form.businessName} onChange={change} required minLength={2} maxLength={100}
               placeholder={t("auth.businessPlaceholder")} autoFocus />
      </label>
      <label>
        {t("auth.email")}
        <input name="email" dir="ltr" type="email" value={form.email} onChange={change} required autoComplete="email" />
      </label>
      <label>
        {t("auth.password")}
        <input name="password" dir="ltr" type="password" value={form.password} onChange={change} required
               minLength={8} maxLength={72} autoComplete="new-password" />
        <small>{t("auth.passwordHint")}</small>
      </label>
      {error && <div className="error">{error}</div>}
      <p className="terms-note">
        {/* the spaces are in the texts: in Hebrew "ל" sticks to the next word */}
        {t("wiz.account.agree")}<Link to="/terms" target="_blank">{t("footer.terms")}</Link>
        {t("wiz.account.and")}<Link to="/privacy" target="_blank">{t("footer.privacy")}</Link>.
      </p>
      <button className="primary" disabled={isLoading}>{isLoading ? t("auth.wait") : t("wiz.account.create")}</button>
      <button type="button" className="link" onClick={onBack} disabled={isLoading}>{t("wiz.back")}</button>
    </form>
  );
}

// Nova reads the site (progress), then the owner checks what it found
function ServicesStep({ site, onDone }) {
  const { t } = usePreferences();
  const [job, setJob] = useState(null);
  const [startError, setStartError] = useState(site.none ? "" : null);

  // Start once, right after the account was created
  useEffect(() => {
    if (site.none) return;
    businessService.startSiteImport(site.url, site.goal).then(setJob)
      .catch((err) => setStartError(getErrorMessage(err)));
  }, [site]);

  // Poll while Nova reads the site
  useEffect(() => {
    if (!job || job.status !== "running") return;
    const id = setTimeout(() => {
      businessService.getSiteImport().then(setJob).catch(() => {});
    }, 1500);
    return () => clearTimeout(id);
  }, [job]);

  const isRunning = startError === null && (!job || job.status === "running");
  if (isRunning) return <ImportProgress job={job} />;

  const failed = startError || job?.status === "failed";
  return (
    <ReviewForm
      note={site.none ? t("wiz.review.noSite") : failed ? `${t("wiz.review.failed")} ${startError || job.error}` : t("wiz.review.found", job.result)}
      isError={Boolean(failed && !site.none)}
      onDone={onDone}
    />
  );
}

export function ImportProgress({ job }) {
  const { t } = usePreferences();
  const order = ["reading", "learning", "saving", "done"];
  const at = order.indexOf(job?.step || "reading");
  const items = [
    { text: t("wiz.progress.reading", job?.pages || 0), done: at > 0 },
    { text: t("wiz.progress.services"), done: at > 1 },
    { text: t("wiz.progress.hours"), done: at > 1 },
    { text: t("wiz.progress.faq"), done: at > 2 },
  ];
  return (
    <div className="wizard-body">
      <h1>{t("wiz.progress.title")}</h1>
      <p className="lead">{t("wiz.progress.lead")}</p>
      <div className="import-progress" role="status">
        <div className="bar-head">
          <span>{t("wiz.progress.learning")}</span>
          <span dir="ltr">{job?.progress || 0}%</span>
        </div>
        <div className="bar"><div style={{ width: `${Math.max(job?.progress || 0, 4)}%` }} /></div>
        <ul>
          {items.map((item) => (
            <li key={item.text} className={item.done ? "done" : ""}>
              <span className="tick">{item.done ? "✓" : ""}</span>{item.text}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

const REVIEW_FIELDS = [
  { name: "services", label: "settings.services", placeholder: "settings.servicesPh", rows: 6, max: 5000 },
  { name: "working_hours", label: "settings.hours", placeholder: "settings.hoursPh", max: 255 },
  { name: "description", label: "settings.description", placeholder: "settings.descriptionPh", rows: 4, max: 5000 },
];

function ReviewForm({ note, isError, onDone }) {
  const { business, setBusiness } = useAuth();
  const { t } = usePreferences();
  const [form, setForm] = useState(null);
  const [error, setError] = useState("");
  const [isSaving, setIsSaving] = useState(false);

  // The business as the import left it
  useEffect(() => {
    businessService.getBusiness().then((b) => {
      setBusiness(b);
      setForm(Object.fromEntries(REVIEW_FIELDS.map((f) => [f.name, b[f.name] || ""])));
    }).catch((err) => setError(getErrorMessage(err)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function save(e) {
    e.preventDefault();
    setIsSaving(true);
    try {
      setBusiness(await businessService.updateBusiness(form));
      onDone();
    } catch (err) {
      setError(getErrorMessage(err));
      setIsSaving(false);
    }
  }

  if (!form) return <div className="wizard-body"><p className="lead">{error || t("dash.loading")}</p></div>;

  return (
    <form className="wizard-body" onSubmit={save}>
      <h1>{t("wiz.review.title")}</h1>
      <div className={isError ? "error" : "note"}>{note}</div>
      {REVIEW_FIELDS.map((f) => (
        <label key={f.name}>
          {t(f.label)}
          {f.rows ? (
            <textarea dir="auto" rows={f.rows} maxLength={f.max} value={form[f.name]}
                      onChange={(e) => setForm({ ...form, [f.name]: e.target.value })} placeholder={t(f.placeholder)} />
          ) : (
            <input dir="auto" maxLength={f.max} value={form[f.name]}
                   onChange={(e) => setForm({ ...form, [f.name]: e.target.value })} placeholder={t(f.placeholder)} />
          )}
        </label>
      ))}
      <small className="muted">{t("wiz.review.later", business?.name || "")}</small>
      {error && <div className="error">{error}</div>}
      <button className="primary" disabled={isSaving}>{isSaving ? t("dash.saving") : t("wiz.review.save")}</button>
    </form>
  );
}

function DoneStep() {
  const { business } = useAuth();
  const { t } = usePreferences();
  return (
    <div className="wizard-body done">
      <div className="big-check">✓</div>
      <h1>{t("wiz.done.title")}</h1>
      <p className="lead">{t("wiz.done.lead")}</p>
      <a className="primary button" href={`/chat/${business.slug}`} target="_blank" rel="noreferrer">{t("wiz.done.try")}</a>
      <Link className="secondary button" to="/dashboard/widget">{t("wiz.done.addToSite")}</Link>
      <Link className="link" to="/dashboard">{t("wiz.done.dashboard")}</Link>
    </div>
  );
}
