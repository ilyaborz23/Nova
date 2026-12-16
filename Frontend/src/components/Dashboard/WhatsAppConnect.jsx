import { useEffect, useRef, useState } from "react";
import { usePreferences } from "../../context/PreferencesContext";
import { businessService } from "../../services/businessService";

const SDK = "https://connect.facebook.net/en_US/sdk.js";
const WAIT_FOR_DETAILS = 5000;

// Meta's script, loaded only on this page and only when the owner can connect by themselves
function loadSdk({ app_id, version }) {
  window.novaFacebook ??= new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = SDK;
    script.async = true;
    script.crossOrigin = "anonymous";
    script.onload = () => {
      window.FB.init({ appId: app_id, autoLogAppEvents: false, xfbml: false, version });
      resolve();
    };
    script.onerror = () => {
      window.novaFacebook = undefined; // the next visit to the page tries again
      reject(new Error("facebook sdk"));
    };
    document.head.append(script);
  });
  return window.novaFacebook;
}

function isFacebook(origin) {
  try {
    const { protocol, hostname } = new URL(origin);
    return protocol === "https:" && (hostname === "facebook.com" || hostname.endsWith(".facebook.com"));
  } catch {
    return false;
  }
}

// "Connect WhatsApp": Meta's own window (Embedded Signup), where the owner logs in and chooses their number.
// The window gives a code (to its callback) and the ids of the account and the number (as a message): both are needed.
export default function WhatsAppConnect({ signup, label, isBusy, run, onError }) {
  const { t } = usePreferences();
  const [ready, setReady] = useState(false);
  const details = useRef(null);

  useEffect(() => {
    let left = false;
    loadSdk(signup).then(() => !left && setReady(true)).catch(() => !left && onError(t("integ.whatsapp.blocked")));
    function onMessage(event) {
      if (!isFacebook(event.origin) || typeof event.data !== "string") return;
      let message;
      try {
        message = JSON.parse(event.data);
      } catch {
        return;
      }
      if (message?.type !== "WA_EMBEDDED_SIGNUP") return;
      if (message.event === "ERROR") onError(`${t("integ.whatsapp.failed")} ${message.data?.error_message || ""}`);
      if (message.data?.waba_id) {
        details.current = {
          account_id: String(message.data.waba_id),
          phone_number_id: message.data.phone_number_id ? String(message.data.phone_number_id) : null,
          in_phone_app: message.event === "FINISH_WHATSAPP_BUSINESS_APP_ONBOARDING",
        };
      }
    }
    window.addEventListener("message", onMessage);
    return () => { left = true; window.removeEventListener("message", onMessage); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [signup.app_id, signup.config_id]);

  async function finish(code) {
    const until = Date.now() + WAIT_FOR_DETAILS;
    while (!details.current && Date.now() < until) await new Promise((r) => setTimeout(r, 200));
    if (!details.current) return onError(t("integ.whatsapp.failed"));
    run(() => businessService.connectWhatsApp({ code, ...details.current }), (r) => t("integ.whatsapp.connected", r.account));
  }

  function open() {
    details.current = null;
    // The callback must be a plain function: Meta's script refuses an async one
    window.FB.login((response) => {
      const code = response.authResponse?.code;
      if (code) finish(code);
      else onError(t("integ.whatsapp.cancelled"));
    }, {
      config_id: signup.config_id,
      response_type: "code",
      override_default_response_type: true,
      extras: { version: "v5" },
    });
  }

  return <button type="button" className="primary" disabled={isBusy || !ready} onClick={open}>{label}</button>;
}
