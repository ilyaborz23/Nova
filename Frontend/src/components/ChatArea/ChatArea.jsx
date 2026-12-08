import { useEffect, useRef, useState } from "react";
import Markdown from "react-markdown";
import { useParams, useSearchParams } from "react-router-dom";
import { getErrorMessage } from "../../services/api";
import { chatService } from "../../services/chatService";
import Logo from "../Logo/Logo";
import BotAvatar from "./BotAvatar";
import { THEME_PRESETS, themeVars } from "./chatTheme";
import { avatarSrc, DEFAULT_BRAND_COLOR, widgetStrings } from "./widgetStrings";
import "./ChatArea.css";

// localStorage can be blocked inside an iframe on some browsers: then the chat simply isn't restored
const storage = {
  get(key) {
    try { return localStorage.getItem(key); } catch { return null; }
  },
  set(key, value) {
    try {
      if (value) localStorage.setItem(key, value);
      else localStorage.removeItem(key);
    } catch { /* ignore */ }
  },
};

// Tell the page around the widget iframe (the business's site) what to do
function postToSite(message) {
  if (window.parent !== window) window.parent.postMessage({ source: "nova-chat", ...message }, "*");
}

// A customer's chat with one business: /chat/:slug  (?embed=1 inside the site widget)
export default function ChatArea() {
  const { slug } = useParams();
  const [searchParams] = useSearchParams();
  const isEmbed = searchParams.get("embed") === "1";
  // ?theme=dark|light (the site's data-theme) replaces the business's background and message colors
  const forcedStyle = THEME_PRESETS[searchParams.get("theme")] || null;
  const storageKey = `nova-chat-${slug}`;

  const [business, setBusiness] = useState(null);
  const [notFound, setNotFound] = useState(false);
  const [conversationId, setConversationId] = useState(() => storage.get(storageKey));
  const [messages, setMessages] = useState([]);
  const [text, setText] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const bottomRef = useRef(null);
  const inputRef = useRef(null);

  const t = widgetStrings[business?.language] || widgetStrings.en;
  const brandColor = business?.brand_color || DEFAULT_BRAND_COLOR;
  const avatar = avatarSrc(business?.avatar_url);
  const botName = business?.bot_name || business?.name || "";

  useEffect(() => {
    chatService
      .getBusiness(slug)
      .then((b) => {
        if (forcedStyle) b = { ...b, theme: { ...b.theme, ...forcedStyle } };
        setBusiness(b);
        document.title = `${b.name} · Chat`;
        // The widget's chat button takes the business's color and icon from here
        postToSite({
          type: "config", color: b.brand_color, avatarUrl: avatarSrc(b.avatar_url), name: b.bot_name || b.name,
          position: b.theme?.position, chatBg: b.theme?.chat_bg, bubble: b.theme?.bubble,
        });
      })
      .catch((err) => (err.response?.status === 404 ? setNotFound(true) : setError(getErrorMessage(err))));
  }, [slug, forcedStyle]);

  // Returning customer: show their earlier conversation
  useEffect(() => {
    const savedId = storage.get(storageKey);
    if (!savedId) return;
    chatService
      .getMessages(slug, savedId)
      .then(setMessages)
      .catch(() => {
        storage.set(storageKey, null);
        setConversationId(null);
      });
  }, [slug, storageKey]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  // The site opened the widget: put the cursor in the input
  useEffect(() => {
    function onMessage(e) {
      if (e.source === window.parent && e.data?.source === "nova-widget" && e.data.type === "opened") {
        inputRef.current?.focus();
      }
    }
    window.addEventListener("message", onMessage);
    return () => window.removeEventListener("message", onMessage);
  }, []);

  function send(e) {
    e.preventDefault();
    sendText(text.trim());
  }

  async function sendText(content) {
    if (!content || isLoading) return;

    setError("");
    setText("");
    setIsLoading(true);
    // Show the customer's message right away
    setMessages((prev) => [...prev, { id: `temp-${Date.now()}`, role: "user", content }]);

    try {
      let id = conversationId;
      if (!id) {
        id = (await chatService.createConversation(slug)).id;
        setConversationId(id);
        storage.set(storageKey, id);
      }
      const { user_message, assistant_message } = await chatService.sendMessage(slug, id, content);
      setMessages((prev) => [...prev.slice(0, -1), user_message, assistant_message]);
    } catch (err) {
      setMessages((prev) => prev.slice(0, -1));
      setText(content);
      setError(getErrorMessage(err));
    } finally {
      setIsLoading(false);
      inputRef.current?.focus();
    }
  }

  function newChat() {
    storage.set(storageKey, null);
    setConversationId(null);
    setMessages([]);
    setText("");
    setError("");
    inputRef.current?.focus();
  }

  function handleKeyDown(e) {
    // Enter sends, Shift+Enter adds a new line
    if (e.key === "Enter" && !e.shiftKey) send(e);
  }

  const rootProps = {
    className: `ChatArea ${isEmbed ? "embed" : ""}`,
    dir: t.dir,
    style: themeVars(brandColor, business?.theme),
  };

  if (notFound) {
    return (
      <div {...rootProps}>
        <div className="empty"><h1>{t.notFound}</h1><p>{t.notFoundText}</p></div>
      </div>
    );
  }

  return (
    <div {...rootProps}>
      <header className="chat-header">
        <span className="avatar"><BotAvatar src={avatar} size={avatar ? 40 : 30} /></span>
        <div className="who">
          <strong>{botName || "…"}</strong>
          <small>
            <span className="online-dot" />
            {t.online}
          </small>
        </div>
        <div className="header-buttons">
          {messages.length > 0 && (
            <button className="new-chat" onClick={newChat} disabled={isLoading} title={t.newChat}>
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2"
                   strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M12 5v14M5 12h14" />
              </svg>
              <span>{t.newChat}</span>
            </button>
          )}
          {isEmbed && (
            <button onClick={() => postToSite({ type: "close" })} title={t.close} aria-label={t.close}>
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4"
                   strokeLinecap="round" aria-hidden="true">
                <path d="M18 6 6 18M6 6l12 12" />
              </svg>
            </button>
          )}
        </div>
      </header>

      <div className="messages">
        {messages.length === 0 && !isLoading && business && (
          <Welcome business={business} avatar={avatar} botName={botName} t={t} onAsk={sendText} />
        )}

        {messages.map((m) => (
          <div key={m.id} className={`message ${m.role}`}>
            <div className="bubble" dir="auto">
              {m.role === "assistant" ? <Markdown components={MARKDOWN_COMPONENTS}>{m.content}</Markdown> : m.content}
            </div>
          </div>
        ))}

        {isLoading && (
          <div className="message assistant">
            <div className="bubble typing">
              <span /><span /><span />
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <form className="composer" onSubmit={send}>
        {error && <div className="error" dir="auto">{error}</div>}
        {business?.cta && <MainButton cta={business.cta} />}
        <div className="input-row">
          <textarea
            ref={inputRef}
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={t.placeholder}
            rows={1}
            dir="auto"
            maxLength={4000}
            autoFocus={!isEmbed}
          />
          <button type="submit" className="send" disabled={!text.trim() || isLoading} aria-label={t.send}>
            <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
              <path d="M3.4 20.4 21 12 3.4 3.6 3.4 10l12.6 2-12.6 2z" />
            </svg>
          </button>
        </div>
        <a className="powered" href="/" target="_blank" rel="noreferrer">
          {t.poweredBy} <Logo size={12} /> <b>Nova</b>
        </a>
      </form>
    </div>
  );
}

// Links in the assistant's answers: Nova's own pages (/register) take the whole tab, other sites open a new one.
// Only http(s) and site paths are links; anything else (javascript:, data:) is shown as plain text.
function ChatLink({ href = "", children }) {
  if (/^https?:\/\//i.test(href)) return <a href={href} target="_blank" rel="noopener noreferrer">{children}</a>;
  if (/^\/(?![/\\])/.test(href)) return <a href={href} target="_top">{children}</a>;
  if (/^(mailto|tel):/i.test(href)) return <a href={href}>{children}</a>;
  return <span>{children}</span>;
}

const MARKDOWN_COMPONENTS = { a: ChatLink };

// The business's main action (e.g. "Book online"), always above the message box.
// Nova's own pages (/register) take the whole tab; the business's links open a new one.
function MainButton({ cta }) {
  const isOwnPage = cta.url.startsWith("/");
  return (
    <a className="cta" href={cta.url} target={isOwnPage ? "_top" : "_blank"} rel="noreferrer" dir="auto">
      <span>{cta.label}</span>
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2"
           strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
    </a>
  );
}

// Icons of the quick-reply buttons, by kind (generic, so they fit any business)
const ICONS = {
  link: <path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z" />,
  ask: <path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z" />,
  idea: <><path d="M9 18h6M10 21h4" /><path d="M12 3a6 6 0 0 0-3.6 10.8c.6.5 1 1.2 1 2V16h5.2v-.2c0-.8.4-1.5 1-2A6 6 0 0 0 12 3z" /></>,
};

// The first screen of an empty chat: who answers, the greeting and the quick-reply buttons
function Welcome({ business, avatar, botName, t, onAsk }) {
  const replies = business.quick_replies || [];
  return (
    <div className="welcome">
      <span className="welcome-avatar"><BotAvatar src={avatar} size={avatar ? 72 : 48} /></span>
      <h2 dir="auto">{botName}</h2>
      {(business.tagline || business.bot_name) && (
        <p className="tagline" dir="auto">{business.tagline || business.name}</p>
      )}
      <p className="welcome-text" dir="auto">{business.greeting || t.greeting(business.name)}</p>

      {replies.length > 0 && (
        <ul className="quick-replies">
          {replies.map((r, i) => {
            const kind = r.url ? "link" : i === replies.length - 1 ? "idea" : "ask";
            const content = (
              <>
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
                     strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{ICONS[kind]}</svg>
                <span dir="auto">{r.label}</span>
                <svg className="chevron" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                     strokeWidth="2" strokeLinecap="round" aria-hidden="true"><path d="m9 6 6 6-6 6" /></svg>
              </>
            );
            return (
              <li key={i}>
                {r.url ? (
                  // Nova's own pages (/register) take the whole tab; the business's links open a new one
                  <a href={r.url} target={r.url.startsWith("/") ? "_top" : "_blank"} rel="noreferrer">{content}</a>
                ) : (
                  <button type="button" onClick={() => onAsk(r.label)}>{content}</button>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
