import { useEffect, useState } from "react";
import { getErrorMessage } from "../../services/api";
import { businessService } from "../../services/businessService";

// 6 digits only; paste "123 456" works too
function CodeInput({ value, onChange, autoFocus = true }) {
  return (
    <input
      className="code-input"
      value={value}
      onChange={(e) => onChange(e.target.value.replace(/\D/g, "").slice(0, 6))}
      inputMode="numeric"
      autoComplete="one-time-code"
      placeholder="123456"
      aria-label="6-digit code"
      autoFocus={autoFocus}
      required
      pattern="\d{6}"
    />
  );
}

// First login: scan the QR code, type the first code -> 2FA is on
export function SetupStep({ mfaToken, onDone, onRestart }) {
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
    <form className="card two-factor" onSubmit={submit}>
      <h1>Protect your account</h1>
      <p className="lead">
        Nova admins log in with a code from an authenticator app too, so a stolen password is not enough.
      </p>

      <ol className="steps">
        <li>Install <b>Google Authenticator</b> or <b>Microsoft Authenticator</b> on your phone.</li>
        <li>In the app tap <b>+</b> and scan this QR code:</li>
      </ol>

      <div className="qr">
        {info ? <img src={info.qr_svg} alt="QR code for the authenticator app" width={200} height={200} /> : <span>Loading…</span>}
      </div>

      {info && (
        <button type="button" className="link-button" onClick={() => setShowKey((s) => !s)}>
          {showKey ? "Hide the key" : "Can't scan? Type a key instead"}
        </button>
      )}
      {info && showKey && (
        <code className="secret" aria-label="Setup key">{info.secret.match(/.{1,4}/g).join(" ")}</code>
      )}

      <label>
        3. Type the 6-digit code the app shows
        <CodeInput value={code} onChange={setCode} autoFocus={false} />
      </label>

      {error && <div className="error">{error}</div>}
      <button className="primary" disabled={isLoading || !info || code.length !== 6}>
        {isLoading ? "Checking…" : "Turn on and continue"}
      </button>
      <button type="button" className="link-button" onClick={onRestart}>Back to login</button>
    </form>
  );
}

// Shown once, right after 2FA was turned on
export function RecoveryCodesStep({ codes, onContinue }) {
  const [saved, setSaved] = useState(false);
  const [copied, setCopied] = useState(false);
  const text = codes.join("\n");

  function copy() {
    navigator.clipboard?.writeText(text).then(() => setCopied(true));
  }

  function download() {
    const blob = new Blob([`Nova recovery codes (each works once)\n\n${text}\n`], { type: "text/plain" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = "nova-recovery-codes.txt";
    link.click();
    URL.revokeObjectURL(link.href);
  }

  return (
    <div className="card two-factor">
      <h1>Save your recovery codes</h1>
      <p className="lead">
        If you lose your phone, log in with one of these codes. Each code works once.
        Keep them somewhere safe: <b>they are shown only now.</b>
      </p>
      <ul className="recovery-codes">
        {codes.map((c) => <li key={c}><code>{c}</code></li>)}
      </ul>
      <div className="row">
        <button type="button" className="secondary" onClick={copy}>{copied ? "Copied ✓" : "Copy"}</button>
        <button type="button" className="secondary" onClick={download}>Download .txt</button>
      </div>
      <label className="check">
        <input type="checkbox" checked={saved} onChange={(e) => setSaved(e.target.checked)} />
        I saved my recovery codes
      </label>
      <button className="primary" disabled={!saved} onClick={onContinue}>Continue</button>
    </div>
  );
}

// Every later login: the code from the app, or a recovery code
export function VerifyStep({ mfaToken, onDone, onRestart }) {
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
      <h1>Two-factor login</h1>
      {useRecovery ? (
        <label>
          One of your recovery codes
          <input value={recoveryCode} onChange={(e) => setRecoveryCode(e.target.value)} autoFocus required
                 placeholder="xxxx-xxxx-xxxx" autoComplete="off" spellCheck={false} maxLength={20} />
        </label>
      ) : (
        <label>
          The 6-digit code from your authenticator app
          <CodeInput value={code} onChange={setCode} />
        </label>
      )}

      {error && <div className="error">{error}</div>}
      <button className="primary" disabled={isLoading || (useRecovery ? !recoveryCode.trim() : code.length !== 6)}>
        {isLoading ? "Checking…" : "Log in"}
      </button>
      <button type="button" className="link-button" onClick={() => { setUseRecovery((r) => !r); setError(""); }}>
        {useRecovery ? "Use the code from the app" : "Lost your phone? Use a recovery code"}
      </button>
      <button type="button" className="link-button" onClick={onRestart}>Back to login</button>
    </form>
  );
}
