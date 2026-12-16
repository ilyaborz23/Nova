import { useCallback, useEffect, useRef, useState } from "react";
import Markdown from "react-markdown";
import { useSearchParams } from "react-router-dom";
import { usePreferences } from "../../context/PreferencesContext";
import { getErrorMessage } from "../../services/api";
import { businessService, formatDate, formatTime, utc } from "../../services/businessService";
import "./Inbox.css";

const PAGE = 50;
const VIEWS = ["all", "waiting", "new", "interested", "customer", "irrelevant"];
const STATUSES = ["new", "interested", "customer", "irrelevant"];
const LIST_REFRESH = 15000; // new chats and new messages show up by themselves
const CHAT_REFRESH = 4000;

// "5 minutes ago", in the page's language
function timeAgo(value, lang) {
  if (!value) return "";
  const seconds = (new Date(utc(value)) - Date.now()) / 1000;
  const format = new Intl.RelativeTimeFormat(lang === "he" ? "he" : "en", { numeric: "auto" });
  for (const [unit, size] of [["day", 86400], ["hour", 3600], ["minute", 60]]) {
    if (Math.abs(seconds) >= size) return format.format(Math.round(seconds / size), unit);
  }
  return format.format(0, "minute");
}

const APPS = { whatsapp: "WhatsApp", instagram: "Instagram" }; // the chats that are not on the site

// The customer's name, else their number or "Website visitor"; the first letter for the round picture
const nameOf = (c, t) => c?.customer_name || c?.leads?.[0]?.name || c?.bookings?.[0]?.name || c?.channel_name
  || c?.channel_phone || (APPS[c?.channel] ? t("inbox.appCustomer", APPS[c.channel]) : t("inbox.visitor"));
const initial = (name) => (name || "?").trim().charAt(0).toUpperCase();

// The inbox: the chats (tabs, search), the open chat (with the owner's reply), and the customer's panel
export default function Conversations() {
  const { t, lang } = usePreferences();
  const [searchParams, setSearchParams] = useSearchParams();
  const openId = searchParams.get("open");
  const [view, setView] = useState("all");
  const [query, setQuery] = useState("");
  const [conversations, setConversations] = useState(null);
  const [counts, setCounts] = useState(null);
  const [hasMore, setHasMore] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState("");

  // One page at a time: one extra row says whether there is a next page
  const loadPage = useCallback((offset) =>
    businessService.getConversations(offset, PAGE + 1, view, query.trim()).then((rows) => {
      setHasMore(rows.length > PAGE);
      return rows.slice(0, PAGE);
    }), [view, query]);

  const refreshList = useCallback(() => {
    businessService.getConversationCounts().then(setCounts).catch(() => {});
    return loadPage(0).then(setConversations).catch((err) => setError(getErrorMessage(err)));
  }, [loadPage]);

  // A new tab or search: from the top (a short pause while typing)
  useEffect(() => {
    const timer = setTimeout(refreshList, query ? 300 : 0);
    const every = setInterval(refreshList, LIST_REFRESH);
    return () => { clearTimeout(timer); clearInterval(every); };
  }, [refreshList, query]);

  function loadMore() {
    setLoadingMore(true);
    loadPage(conversations.length)
      .then((rows) => setConversations((prev) => {
        const seen = new Set(prev.map((c) => c.id)); // a chat may move between pages while reading
        return [...prev, ...rows.filter((c) => !seen.has(c.id))];
      }))
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setLoadingMore(false));
  }

  const open = (id) => setSearchParams(id ? { open: id } : {});

  return (
    <div className={`inbox ${openId ? "has-open" : ""}`}>
      <aside className="inbox-list">
        <div className="inbox-head">
          <h1>{t("conv.title")}</h1>
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)}
                 placeholder={t("inbox.search")} aria-label={t("inbox.search")} />
          <div className="inbox-tabs" role="tablist">
            {VIEWS.map((v) => (
              <button key={v} type="button" role="tab" aria-selected={view === v}
                      className={`tab-${v} ${view === v ? "on" : ""}`} onClick={() => setView(v)}>
                {t(`inbox.view.${v}`)}
                {counts && <b>{counts[v]}</b>}
              </button>
            ))}
          </div>
        </div>

        {error && <div className="error">{error}</div>}
        <ul className="inbox-rows">
          {conversations === null ? (
            !error && <li className="muted pad">{t("dash.loading")}</li>
          ) : conversations.length === 0 ? (
            <li className="muted pad">{view === "all" && !query ? t("conv.empty") : t("inbox.empty")}</li>
          ) : conversations.map((c) => (
            <li key={c.id}>
              <button type="button" className={c.id === openId ? "active" : ""} onClick={() => open(c.id)}>
                <span className={`avatar s-${c.status}`}>{initial(nameOf(c, t))}</span>
                <span className="row-main">
                  <span className="row-top">
                    <b>{nameOf(c, t)}</b>
                    <small>{timeAgo(c.last_message_at || c.created_at, lang)}</small>
                  </span>
                  <span className="row-last" dir="auto">{c.last_message || c.title}</span>
                  <span className="row-tags">
                    {c.needs_human ? <span className="chip waiting">{t("inbox.view.waiting")}</span> : null}
                    {APPS[c.channel] ? <span className={`chip app-${c.channel}`}>{APPS[c.channel]}</span> : null}
                    <span className={`chip s-${c.status}`}>{t(`inbox.view.${c.status}`)}</span>
                    {c.has_booking ? <span className="chip">📅 {t("inbox.booking")}</span> : null}
                  </span>
                </span>
              </button>
            </li>
          ))}
          {hasMore && (
            <li className="pad">
              <button className="secondary load-more" onClick={loadMore} disabled={loadingMore}>
                {loadingMore ? t("dash.loading") : t("conv.more")}
              </button>
            </li>
          )}
        </ul>
      </aside>

      {openId ? (
        <OpenChat key={openId} id={openId} onBack={() => open(null)} onChanged={refreshList} />
      ) : (
        <div className="inbox-empty muted">{t("inbox.choose")}</div>
      )}
    </div>
  );
}

// The open chat in the middle and the customer's panel at the side
function OpenChat({ id, onBack, onChanged }) {
  const { t, lang } = usePreferences();
  const [details, setDetails] = useState(null);
  const [messages, setMessages] = useState([]);
  const [reply, setReply] = useState("");
  const [sending, setSending] = useState(false);
  const [notes, setNotes] = useState("");
  const [savedNotes, setSavedNotes] = useState(false);
  const [error, setError] = useState("");
  const [cancelled, setCancelled] = useState(null); // after a cancellation: was the customer told?
  const bottom = useRef(null);
  const lastId = useRef(0);

  const loadDetails = useCallback(() => businessService.getConversation(id).then((d) => {
    setDetails(d);
    return d;
  }), [id]);

  // The messages, then only the new ones every few seconds (the customer and the bot keep writing)
  useEffect(() => {
    let stopped = false;
    lastId.current = 0;
    loadDetails().then((d) => setNotes(d.notes || "")).catch((err) => setError(getErrorMessage(err)));
    const fetchNew = () => businessService.getConversationMessages(id, lastId.current).then((rows) => {
      if (stopped || !rows.length) return;
      lastId.current = rows.at(-1).id;
      setMessages((prev) => [...prev, ...rows]);
    });
    fetchNew().catch((err) => setError(getErrorMessage(err)));
    const every = setInterval(() => { fetchNew().catch(() => {}); loadDetails().catch(() => {}); }, CHAT_REFRESH);
    return () => { stopped = true; clearInterval(every); };
  }, [id, loadDetails]);

  useEffect(() => { bottom.current?.scrollIntoView({ block: "end" }); }, [messages.length]);

  async function send(e) {
    e.preventDefault();
    const text = reply.trim();
    if (!text) return;
    setSending(true);
    setError("");
    try {
      const message = await businessService.sendOwnerMessage(id, text);
      lastId.current = Math.max(lastId.current, message.id);
      setMessages((prev) => [...prev, message]);
      setReply("");
      loadDetails();
      onChanged();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSending(false);
    }
  }

  async function backToBot() {
    try {
      await businessService.releaseConversation(id);
      await loadDetails();
      onChanged();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  }

  async function setStatus(status) {
    try {
      setDetails(await businessService.updateConversation(id, { status }));
      onChanged();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  }

  // The time becomes free again here, in Google Calendar and in the CRM, and the customer is told
  async function cancelBooking(booking) {
    if (!confirm(t("bookings.confirmCancel", booking.name))) return;
    setError("");
    setCancelled(null);
    try {
      const { customer } = await businessService.setBookingStatus(booking.id, "cancelled");
      if (customer) setCancelled({ ok: customer === "sent", text: t(`bookings.told.${customer}`, booking.phone) });
      await loadDetails();
      onChanged();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  }

  async function saveNotes() {
    if ((details?.notes || "") === notes.trim()) return;
    try {
      setDetails(await businessService.updateConversation(id, { notes }));
      setSavedNotes(true);
      setTimeout(() => setSavedNotes(false), 2000);
    } catch (err) {
      setError(getErrorMessage(err));
    }
  }

  const name = nameOf(details, t);
  const phone = details?.leads?.[0]?.phone || details?.bookings?.[0]?.phone || details?.channel_phone;
  const whatsapp = phone && `https://wa.me/${phone.replace(/\D/g, "").replace(/^0/, "972")}`;

  return (
    <>
      <section className="inbox-chat">
        <header>
          <button type="button" className="back" onClick={onBack} aria-label={t("inbox.back")}>
            {lang === "he" ? "→" : "←"}
          </button>
          <span className={`avatar s-${details?.status}`}>{initial(name)}</span>
          <span className="who">
            <b>{name}</b>
            <small>{APPS[details?.channel] || t("inbox.siteChat")}</small>
          </span>
          {details?.mode === "human" && (
            <button type="button" className="secondary small" onClick={backToBot}>{t("inbox.backToBot")}</button>
          )}
        </header>

        <div className="inbox-messages">
          {messages.map((m) => (
            <div key={m.id} className={`bubble-row ${m.role}`}>
              <div className="bubble" dir="auto">
                <small>{t(`conv.${{ user: "customer", assistant: "assistant", owner: "team" }[m.role] || "assistant"}`)}</small>
                {m.role === "user" ? <p>{m.content}</p> : <Markdown disallowedElements={["img"]}>{m.content}</Markdown>}
                {m.cards?.map((c, i) => (
                  <p key={i} className="shown-cards">
                    {c.type === "products"
                      ? `🛍 ${t("conv.shownProducts")}: ${c.items.map((p) => p.title).join(", ")}`
                      : `☑ ${c.question ? `${c.question}: ` : ""}${c.options.map((o) => o.label).join(" / ")}`}
                  </p>
                ))}
                <time>{formatTime(m.created_at)}</time>
              </div>
            </div>
          ))}
          <div ref={bottom} />
        </div>

        {error && <div className="error">{error}</div>}
        {details?.needs_human ? <p className="inbox-banner waiting">{t("inbox.waiting")}</p>
          : details?.mode === "human" ? <p className="inbox-banner">{t("inbox.human")}</p> : null}
        <form className="inbox-reply" onSubmit={send}>
          <textarea rows={2} value={reply} onChange={(e) => setReply(e.target.value)} placeholder={t("inbox.reply")}
                    dir="auto" maxLength={4000}
                    onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) send(e); }} />
          <button type="submit" className="primary" disabled={sending || !reply.trim()}>{t("inbox.send")}</button>
        </form>
      </section>

      <aside className="inbox-side">
        <div className="side-who">
          <span className={`avatar big s-${details?.status}`}>{initial(name)}</span>
          <b>{name}</b>
          <small>{APPS[details?.channel] || t("inbox.siteChat")}</small>
        </div>

        <label className="side-block">
          <span>{t("inbox.status")}</span>
          <select value={details?.status || "new"} onChange={(e) => setStatus(e.target.value)}>
            {STATUSES.map((s) => <option key={s} value={s}>{t(`inbox.view.${s}`)}</option>)}
          </select>
        </label>

        <div className="side-block">
          <span>{t("inbox.phone")}</span>
          {phone ? (
            <p className="phone">
              <a href={`tel:${phone}`} dir="ltr">{phone}</a>
              <a href={whatsapp} target="_blank" rel="noreferrer" className="wa">WhatsApp</a>
            </p>
          ) : <p className="muted small">{t("inbox.noPhone")}</p>}
        </div>

        {details?.leads?.length > 0 && (
          <div className="side-block">
            <span>{t("inbox.requests")}</span>
            {details.leads.map((l) => (
              <p key={l.id} className="side-item">{l.note || l.name}<small>{formatTime(l.created_at)}</small></p>
            ))}
          </div>
        )}

        {details?.bookings?.length > 0 && (
          <div className="side-block">
            <span>{t("inbox.bookings")}</span>
            {details.bookings.map((b) => (
              <p key={b.id} className={`side-item booking-${b.status}`}>
                📅 {b.service}
                <small>{formatDate(b.starts_at)} · {t(`inbox.bookingStatus.${b.status}`)}</small>
                {b.status !== "cancelled" && (
                  <button type="button" className="link danger" onClick={() => cancelBooking(b)}>{t("bookings.cancel")}</button>
                )}
              </p>
            ))}
            {cancelled && <div className={cancelled.ok ? "success" : "error"}>{cancelled.text}</div>}
          </div>
        )}

        <label className="side-block">
          <span>{t("inbox.notes")} {savedNotes && <em className="saved">✓ {t("inbox.saved")}</em>}</span>
          <textarea rows={4} value={notes} onChange={(e) => setNotes(e.target.value)} onBlur={saveNotes}
                    placeholder={t("inbox.notesPlaceholder")} dir="auto" maxLength={5000} />
          <small className="muted">{t("inbox.notesHint")}</small>
        </label>

        <div className="side-block">
          <span>{t("inbox.chat")}</span>
          <p className="muted small">
            {t("inbox.started")}: {formatTime(details?.created_at)} · {t("conv.messages", details?.message_count ?? 0)}
          </p>
        </div>
      </aside>
    </>
  );
}
