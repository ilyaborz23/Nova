import { useEffect, useState } from "react";
import Markdown from "react-markdown";
import { adminService } from "../../services/adminService";
import { getErrorMessage } from "../../services/api";
import { formatTime } from "../../services/businessService";

const ADMIN_LOCALE = "en-GB"; // the admin panel is in English
import { ActivityChart } from "./charts";
import { METRICS } from "./metrics";
import WhatsAppForm from "./WhatsAppForm";

const LANGUAGES = { en: "English", he: "Hebrew", ru: "Russian" };
const ROLE_NAMES = { user: "Customer", assistant: "Bot", owner: "Team" };

// One business in detail: opens from the side when the admin clicks a row
export default function BusinessDrawer({ businessId, onClose, onToggleActive, onDelete, busy, onChanged }) {
  const [business, setBusiness] = useState(null);
  const [activity, setActivity] = useState(null);
  const [openChat, setOpenChat] = useState(null);
  const [messages, setMessages] = useState({});
  const [error, setError] = useState("");
  const [limitInput, setLimitInput] = useState("");
  const [savingLimit, setSavingLimit] = useState(false);

  useEffect(() => {
    Promise.all([adminService.getBusiness(businessId), adminService.getBusinessActivity(businessId)])
      .then(([b, a]) => {
        setBusiness(b);
        setLimitInput(b.monthly_chat_limit ?? "");
        setActivity(a);
      })
      .catch((err) => setError(getErrorMessage(err)));
  }, [businessId]);

  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  function toggleChat(id) {
    setOpenChat((current) => (current === id ? null : id));
    if (!messages[id]) {
      adminService
        .getConversationMessages(businessId, id)
        .then((list) => setMessages((prev) => ({ ...prev, [id]: list })))
        .catch((err) => setError(getErrorMessage(err)));
    }
  }

  // trialDays: undefined = keep the trial, 0 = end it, 14 = a new 14-day trial
  function savePlan(plan, trialDays) {
    setSavingLimit(true);
    adminService
      .setPlan(businessId, plan, trialDays)
      .then((b) => {
        setBusiness(b);
        onChanged?.(); // the list's plan column and the monthly total
      })
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setSavingLimit(false));
  }

  function saveFree(isFree) {
    setSavingLimit(true);
    adminService
      .setFree(businessId, isFree)
      .then((b) => {
        setBusiness(b);
        onChanged?.();
      })
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setSavingLimit(false));
  }

  function saveLimit(e) {
    e.preventDefault();
    setSavingLimit(true);
    adminService
      .setChatLimit(businessId, limitInput === "" ? null : Number(limitInput))
      .then((b) => {
        setBusiness(b);
        setLimitInput(b.monthly_chat_limit ?? "");
      })
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setSavingLimit(false));
  }

  const settings = business && [
    ["Description", business.description],
    ["Services and prices", business.services],
    ["Working hours", business.working_hours],
    ["Time zone", business.timezone],
    ["Tone", business.tone],
    ["Greeting", business.greeting],
    ["Assistant name", business.bot_name],
    ["Chat language", LANGUAGES[business.widget_language]],
  ];

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <div className="drawer" role="dialog" aria-modal="true" aria-label="Business details"
             onClick={(e) => e.stopPropagation()}>
        <header>
          <div>
            <h2>{business?.name || "…"}</h2>
            {business && (
              <small className="muted">
                {business.owner_email} · joined {formatTime(business.created_at, ADMIN_LOCALE)} ·{" "}
                <a href={`/chat/${business.slug}`} target="_blank" rel="noreferrer">open chat ↗</a>
              </small>
            )}
          </div>
          <button className="icon-button" onClick={onClose} aria-label="Close">✕</button>
        </header>

        {error && <div className="error">{error}</div>}
        {!business ? (
          !error && <p className="muted">Loading…</p>
        ) : (
          <div className="drawer-body">
            <div className="mini-stats">
              <div><b>{business.totals.conversations}</b><span>chats</span></div>
              <div><b>{business.totals.customer_messages}</b><span>messages</span></div>
              <div><b>{business.totals.leads}</b><span>leads</span></div>
              <div><b>{business.totals.bookings}</b><span>bookings</span></div>
              <div>
                <span className={`badge ${business.is_active ? "active" : "off"}`}>
                  {business.is_active ? "● Active" : "■ Blocked"}
                </span>
              </div>
            </div>

            {activity && (
              <ActivityChart activity={activity} metrics={METRICS.filter((m) => m.key !== "businesses")} />
            )}

            <section>
              <h3>Plan</h3>
              <div className="limit-form">
                <select value={business.features.plan} disabled={savingLimit} aria-label="Plan"
                        onChange={(e) => savePlan(e.target.value)}>
                  <option value="social">Social · 199 ₪ · no site chat</option>
                  <option value="start">Start · 249 ₪ · 300 chats</option>
                  <option value="business">Business · 449 ₪ · 1000 chats</option>
                  <option value="shop">Shop · 749 ₪ · 3000 chats + products</option>
                </select>
              </div>
              <p className="muted">
                {business.features.trial
                  ? <>Free trial until <b>{new Date(business.trial_ends_at + "Z").toLocaleDateString("en-GB")}</b>. </>
                  : "No free trial now. "}
                {["social", "start"].includes(business.features.plan) && (
                  <button type="button" className="link" disabled={savingLimit}
                          onClick={() => savePlan(business.features.plan, 14)}>Give 14 days of trial</button>
                )}
                {business.features.trial && (
                  <> · <button type="button" className="link danger" disabled={savingLimit}
                               onClick={() => savePlan(business.features.plan, 0)}>End trial</button></>
                )}
              </p>
              <label className="free-toggle">
                <input type="checkbox" checked={Boolean(business.is_free)} disabled={savingLimit}
                       onChange={(e) => saveFree(e.target.checked)} />
                <span>Free: does not pay (your own chat, a friend). Keeps the plan, left out of "Plans a month".</span>
              </label>
            </section>

            <section>
              <h3>Monthly chat limit</h3>
              <p className="muted">
                This month: <b>{business.usage.conversations}</b> of {business.usage.limit} new customer chats.
              </p>
              <form className="limit-form" onSubmit={saveLimit}>
                <input type="number" min="0" max="1000000" value={limitInput}
                       placeholder={`plan's (${business.default_chat_limit})`}
                       onChange={(e) => setLimitInput(e.target.value)} aria-label="Monthly chat limit" />
                <button className="secondary" disabled={savingLimit}>{savingLimit ? "Saving…" : "Save"}</button>
              </form>
              <small className="muted">Empty = the plan's limit. Saving also lets the owner be emailed again this month.</small>
            </section>

            <WhatsAppForm businessId={businessId} />

            <section>
              <h3>Settings</h3>
              <dl className="settings-list">
                {settings.map(([label, value]) => (
                  <div key={label}>
                    <dt>{label}</dt>
                    <dd dir="auto">{value || <span className="muted">—</span>}</dd>
                  </div>
                ))}
                <div>
                  <dt>Brand color</dt>
                  <dd><span className="swatch" style={{ background: business.brand_color }} /> {business.brand_color}</dd>
                </div>
              </dl>
            </section>

            <section>
              <h3>Knowledge base ({business.documents.length})</h3>
              {business.documents.length === 0 ? (
                <p className="muted">No documents uploaded.</p>
              ) : (
                <ul className="plain-list">
                  {business.documents.map((d) => (
                    <li key={d.id}>
                      📄 {d.filename} <small className="muted">· {d.chunk_count} chunks · {formatTime(d.created_at, ADMIN_LOCALE)}</small>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section>
              <h3>Latest conversations</h3>
              {business.conversations.length === 0 ? (
                <p className="muted">No conversations yet.</p>
              ) : (
                <ul className="plain-list chats">
                  {business.conversations.map((c) => (
                    <li key={c.id}>
                      <button className="chat-row" onClick={() => toggleChat(c.id)} aria-expanded={openChat === c.id}>
                        <span dir="auto">{c.title}</span>
                        <small className="muted">
                          {c.message_count} messages · {formatTime(c.last_message_at || c.created_at, ADMIN_LOCALE)}
                        </small>
                      </button>
                      {openChat === c.id && (
                        <div className="chat-thread">
                          {!messages[c.id] ? (
                            <p className="muted">Loading…</p>
                          ) : (
                            messages[c.id].map((m) => (
                              <div key={m.id} className={`msg ${m.role}`} dir="auto">
                                <small>{ROLE_NAMES[m.role]} · {formatTime(m.created_at, ADMIN_LOCALE)}</small>
                                {m.role === "user" ? <p>{m.content}</p> : <Markdown disallowedElements={["img"]}>{m.content}</Markdown>}
                              </div>
                            ))
                          )}
                        </div>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </section>

            {!business.is_admin && (
              <footer className="drawer-actions">
                <button className="secondary" disabled={busy} onClick={() => onToggleActive(business)}>
                  {business.is_active ? "Block business" : "Unblock business"}
                </button>
                <button className="secondary danger" disabled={busy} onClick={() => onDelete(business)}>
                  Delete business
                </button>
              </footer>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
