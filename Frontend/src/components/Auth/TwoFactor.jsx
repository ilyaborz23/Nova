import { useEffect, useState } from "react";
import { usePreferences } from "../../context/PreferencesContext";
import { getErrorMessage } from "../../services/api";
import { businessService } from "../../services/businessService";

// The texts mark bold words with <b>...</b>: shown as <b> elements, never as HTML
function Rich({ text }) {
  return text.split(/(<b>.*?<\/b>)/).map((part, i) =>
    part.startsWith("<b>") ? <b key={i}>{part.slice(3, -4)}</b> : part);
}

// 6 digits only; paste "123 456" works too
function CodeInput({ value, onChange, autoFocus = true }) {
  const { t } = usePreferences();
  return (
    <input
      className="code-input"
      dir="ltr"
      value={value}
      onChange={(e) => onChange(e.target.value.replace(/\D/g, "").slice(0, 6))}
      inputMode="numeric"
      autoComplete="one-time-code"
      placeholder="123456"
      aria-label={t("tfa.codeLabel")}
      autoFocus={autoFocus}
      required
      pattern="\d{6}"
    />
  );
}

// First login (or right after sign-up): scan the QR code, type the first code -> 2FA is on.
// `className`: a card of its own on the login page, or the body of a sign-up wizard step.
export function SetupStep({ mfaToken, onDone, onRestart, className = "card two-factor" }) {
  const { t } = usePreferences();
  const [info, setInfo] = useState(null);
  const [code, setCode] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    businessService.twoFactorSetup(mfaToken).then(setInfo).catch((err) => setError(getErrorMessage(err)));
  }, [mfaToken]);

  async function submit(e) {
    e.preventDefault();
    setError("");
    setIsLoading(true);
    try {
      onDone(await businessService.twoFactorEnable(mfaToken, code));
    } catch (err) {
      setError(getErrorMessage(err));
      setCode("");
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <form className={className} onSubmit={submit}>
      <h1>{t("tfa.setup.title")}</h1>
      <p className="lead">{t("tfa.setup.lead")}</p>

      <ol className="steps">
        <li><Rich text={t("tfa.setup.step1")} /></li>
        <li><Rich text={t("tfa.setup.step2")} /></li>
      </ol>

      <div className="qr">
        {info ? <img src={info.qr_svg} alt={t("tfa.setup.qrAlt")} width={200} height={200} /> : <span>{t("tfa.setup.loading")}</span>}
      </div>

      {info && (
        <button type="button" className="link-button" onClick={() => setShowKey((s) => !s)}>
          {showKey ? t("tfa.setup.hideKey") : t("tfa.setup.showKey")}
        </button>
      )}
      {info && showKey && (
        <code className="secret" dir="ltr" aria-label={t("tfa.setup.key")}>{info.secret.match(/.{1,4}/g).join(" ")}</code>
      )}

      <label>
        {t("tfa.setup.step3")}
        <CodeInput value={code} onChange={setCode} autoFocus={false} />
      </label>

      {error && <div className="error">{error}</div>}
      <button className="primary" disabled={isLoading || !info || code.length !== 6}>
        {isLoading ? t("tfa.checking") : t("tfa.setup.submit")}
      </button>
      {onRestart && <button type="button" className="link-button" onClick={onRestart}>{t("tfa.backToLogin")}</button>}
    </form>
  );
}

// Shown once, right after 2FA was turned on
export function RecoveryCodesStep({ codes, onContinue, className = "card two-factor" }) {
  const { t } = usePreferences();
  const [saved, setSaved] = useState(false);
  const [copied, setCopied] = useState(false);
  const text = codes.join("\n");

  function copy() {
    navigator.clipboard?.writeText(text).then(() => setCopied(true));
  }

  function download() {
    const blob = new Blob([`${t("tfa.codes.fileTitle")}\n\n${text}\n`], { type: "text/plain" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = "nova-recovery-codes.txt";
    link.click();
    URL.revokeObjectURL(link.href);
  }

  return (
    <div className={className}>
      <h1>{t("tfa.codes.title")}</h1>
      <p className="lead"><Rich text={t("tfa.codes.lead")} /></p>
      <ul className="recovery-codes" dir="ltr">
        {codes.map((c) => <li key={c}><code>{c}</code></li>)}
      </ul>
      <div className="row">
        <button type="button" className="secondary" onClick={copy}>{copied ? t("tfa.codes.copied") : t("tfa.codes.copy")}</button>
        <button type="button" className="secondary" onClick={download}>{t("tfa.codes.download")}</button>
      </div>
      <label className="check">
        <input type="checkbox" checked={saved} onChange={(e) => setSaved(e.target.checked)} />
        {t("tfa.codes.saved")}
      </label>
      <button className="primary" disabled={!saved} onClick={onContinue}>{t("tfa.codes.continue")}</button>
    </div>
  );
}

// Every later login: the code from the app, or a recovery code
export function VerifyStep({ mfaToken, onDone, onRestart }) {
  const { t } = usePreferences();
  const [useRecovery, setUseRecovery] = useState(false);
  const [code, setCode] = useState("");
  const [recoveryCode, setRecoveryCode] = useState("");
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setError("");
    setIsLoading(true);
    try {
      onDone(await businessService.twoFactorVerify(mfaToken, useRecovery ? { recoveryCode } : { code }));
    } catch (err) {
      setError(getErrorMessage(err));
      setCode("");
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <form className="card two-factor" onSubmit={submit}>
      <h1>{t("tfa.verify.title")}</h1>
      {useRecovery ? (
        <label>
          {t("tfa.verify.recovery")}
          <input dir="ltr" value={recoveryCode} onChange={(e) => setRecoveryCode(e.target.value)} autoFocus required
                 placeholder="xxxx-xxxx-xxxx" autoComplete="off" spellCheck={false} maxLength={20} />
        </label>
      ) : (
        <label>
          {t("tfa.verify.code")}
          <CodeInput value={code} onChange={setCode} />
        </label>
      )}

      {error && <div className="error">{error}</div>}
      <button className="primary" disabled={isLoading || (useRecovery ? !recoveryCode.trim() : code.length !== 6)}>
        {isLoading ? t("tfa.checking") : t("tfa.verify.submit")}
      </button>
      <button type="button" className="link-button" onClick={() => { setUseRecovery((r) => !r); setError(""); }}>
        {useRecovery ? t("tfa.verify.useApp") : t("tfa.verify.useRecovery")}
      </button>
      <button type="button" className="link-button" onClick={onRestart}>{t("tfa.backToLogin")}</button>
    </form>
  );
}
