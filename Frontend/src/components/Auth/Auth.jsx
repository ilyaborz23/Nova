import { useState } from "react";
import { Link, Navigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { getErrorMessage } from "../../services/api";
import { businessService } from "../../services/businessService";
import Logo from "../Logo/Logo";
import { RecoveryCodesStep, SetupStep, VerifyStep } from "./TwoFactor";
import "./Auth.css";

// Login and registration of business owners: mode = "login" | "register"
export default function Auth({ mode }) {
  const isRegister = mode === "register";
  const { business, login } = useAuth();
  const [form, setForm] = useState({ email: "", password: "", businessName: "" });
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  // After the password: { mfaToken, step: "setup" | "verify" | "codes", session? }
  const [twoFactor, setTwoFactor] = useState(null);

  // Where to go once logged in: a new owner starts with the business settings, an admin with the admin panel
  const [afterLogin, setAfterLogin] = useState(null);

  if (business) return <Navigate to={afterLogin || (business.is_admin ? "/admin" : "/dashboard")} replace />;

  function finish(session) {
    setAfterLogin(session.business.is_admin ? "/admin" : isRegister ? "/dashboard/settings" : "/dashboard");
    login(session);
  }

  function restart() {
    setTwoFactor(null);
    setForm((f) => ({ ...f, password: "" }));
  }

  if (twoFactor) {
    return (
      <div className="Auth">
        {twoFactor.step === "setup" && (
          <SetupStep mfaToken={twoFactor.mfaToken} onRestart={restart}
                     onDone={(session) => setTwoFactor({ step: "codes", session })} />
        )}
        {twoFactor.step === "codes" && (
          <RecoveryCodesStep codes={twoFactor.session.recovery_codes} onContinue={() => finish(twoFactor.session)} />
        )}
        {twoFactor.step === "verify" && (
          <VerifyStep mfaToken={twoFactor.mfaToken} onRestart={restart} onDone={finish} />
        )}
      </div>
    );
  }

  function change(e) {
    setForm({ ...form, [e.target.name]: e.target.value });
  }

  async function submit(e) {
    e.preventDefault();
    setError("");
    setIsLoading(true);
    try {
      const data = isRegister
        ? await businessService.register(form.email, form.password, form.businessName)
        : await businessService.login(form.email, form.password);
      // An owner is logged in now; a Nova admin needs the second step (a code from the authenticator app)
      if (data.token) finish(data);
      else setTwoFactor({ mfaToken: data.mfa_token, step: data.mfa });
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="Auth">
      <form className="card" onSubmit={submit}>
        <Logo size={48} className="logo" />
        <h1>{isRegister ? "Create your business assistant" : "Welcome back"}</h1>

        {isRegister && (
          <label>
            Business name
            <input name="businessName" value={form.businessName} onChange={change}
                   required minLength={2} maxLength={100} placeholder="Bella Hair Studio" />
          </label>
        )}
        <label>
          Email
          <input name="email" type="email" value={form.email} onChange={change} required autoComplete="email" />
        </label>
        <label>
          Password
          <input name="password" type="password" value={form.password} onChange={change} required
                 minLength={isRegister ? 8 : undefined} maxLength={72}
                 autoComplete={isRegister ? "new-password" : "current-password"} />
          {isRegister && <small>At least 8 characters</small>}
        </label>

        {error && <div className="error">{error}</div>}

        <button className="primary" disabled={isLoading}>
          {isLoading ? "Please wait…" : isRegister ? "Create account" : "Log in"}
        </button>

        <p className="switch">
          {isRegister ? (
            <>Already have an account? <Link to="/login">Log in</Link></>
          ) : (
            <>New to Nova? <Link to="/register">Create an account</Link></>
          )}
        </p>
      </form>
    </div>
  );
}
