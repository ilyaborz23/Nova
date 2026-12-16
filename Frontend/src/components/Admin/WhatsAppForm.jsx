import { useEffect, useState } from "react";
import { adminService } from "../../services/adminService";
import { getErrorMessage } from "../../services/api";

const EMPTY = { phone_number_id: "", account_id: "", token: "" };
const FIELDS = [
  ["phone_number_id", "Phone Number ID"],
  ["account_id", "Messaging account ID"],
  ["token", "Access token"],
];

// Connects a business's WhatsApp number by hand, with the values of Meta's "Try it out" page.
// The token goes to the server only: it is stored encrypted and never comes back.
export default function WhatsAppForm({ businessId }) {
  const [state, setState] = useState(null);
  const [values, setValues] = useState(EMPTY);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    adminService.getWhatsApp(businessId).then(setState).catch((err) => setError(getErrorMessage(err)));
  }, [businessId]);

  function run(action) {
    setBusy(true);
    setError("");
    action()
      .then(() => adminService.getWhatsApp(businessId))
      .then((s) => {
        setState(s);
        setValues(EMPTY);
      })
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setBusy(false));
  }

  function save(e) {
    e.preventDefault();
    const trimmed = Object.fromEntries(Object.entries(values).map(([k, v]) => [k, v.trim()]));
    run(() => adminService.setWhatsApp(businessId, trimmed));
  }

  return (
    <section>
      <h3>WhatsApp</h3>
      {error && <div className="error">{error}</div>}
      <p className="muted">
        {state?.connected ? (
          <>
            Connected: <b>{state.account}</b> ·{" "}
            <button type="button" className="link danger" disabled={busy}
                    onClick={() => run(() => adminService.deleteWhatsApp(businessId))}>Disconnect</button>
          </>
        ) : "Not connected."}
      </p>
      {state?.last_error && <div className="error">Last error: {state.last_error}</div>}
      <form className="whatsapp-form" onSubmit={save}>
        {FIELDS.map(([key, label]) => (
          // Not type="password": the browser would take the form for a login and fill in the admin's email and password
          <input key={key} type="text" name={`meta-${key}`} className={key === "token" ? "masked" : undefined}
                 autoComplete="off" spellCheck={false} data-1p-ignore data-lpignore="true" required
                 inputMode={key === "token" ? undefined : "numeric"} placeholder={label} aria-label={label}
                 value={values[key]} onChange={(e) => setValues((v) => ({ ...v, [key]: e.target.value }))} />
        ))}
        <button className="secondary" disabled={busy}>{state?.connected ? "Replace" : "Connect"}</button>
      </form>
      <small className="muted">From Meta: WhatsApp → Step 1. Try it out. The token of that page ends soon, paste a new one then.</small>
    </section>
  );
}
