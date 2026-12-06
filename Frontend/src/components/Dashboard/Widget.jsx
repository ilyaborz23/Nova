import { useState } from "react";
import { useAuth } from "../../context/AuthContext";
import WidgetAppearance from "./WidgetAppearance";

export default function Widget() {
  const { business } = useAuth();
  const [copied, setCopied] = useState("");
  const origin = window.location.origin;
  const chatUrl = `${origin}/chat/${business.slug}`;
  const snippet = `<script src="${origin}/widget.js" data-business="${business.slug}" defer></script>`;

  async function copy(text, what) {
    await navigator.clipboard.writeText(text);
    setCopied(what);
    setTimeout(() => setCopied(""), 2000);
  }

  return (
    <>
      <h1>Add the assistant to your site</h1>

      <WidgetAppearance />

      <div className="card">
        <h2>Chat button on your website</h2>
        <p className="muted">
          Paste this line before <code>&lt;/body&gt;</code> on every page of your site.
          A round chat button appears in the bottom right corner; a click opens the chat above it.
        </p>
        <pre className="code">{snippet}</pre>
        <button className="secondary" onClick={() => copy(snippet, "snippet")}>
          {copied === "snippet" ? "Copied ✓" : "Copy code"}
        </button>
      </div>

      <div className="card">
        <h2>Direct link</h2>
        <p className="muted">Share it in Instagram, WhatsApp, Google Maps or on a QR code.</p>
        <pre className="code">{chatUrl}</pre>
        <div className="row">
          <button className="secondary" onClick={() => copy(chatUrl, "link")}>
            {copied === "link" ? "Copied ✓" : "Copy link"}
          </button>
          <a className="secondary" href={chatUrl} target="_blank" rel="noreferrer">Open the chat</a>
        </div>
        <p className="muted small">You can change the address ({business.slug}) in Business settings.</p>
      </div>
    </>
  );
}
