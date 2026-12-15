import { useEffect, useRef, useState } from "react";
import Markdown from "react-markdown";
import { useParams, useSearchParams } from "react-router-dom";
import { getErrorMessage } from "../../services/api";
import { chatService } from "../../services/chatService";
import Logo from "../Logo/Logo";
import BotAvatar from "./BotAvatar";
import { Choices, ProductCards } from "./ChatCards";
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

// How often the chat asks for new messages: often while a person from the team answers, rarely otherwise
// (the owner can also take over a bot chat from the dashboard)
const POLL_HUMAN_MS = 3000;
const POLL_BOT_MS = 10000;

// Adds messages that are not in the list yet (the same message can come from a reply and from polling)
function mergeMessages(list, incoming) {
  const ids = new Set(list.map((m) => m.id));
  return [...list, ...incoming.filter((m) => m && !ids.has(m.id))];
}

function lastSavedId(list) {
  return list.reduce((max, m) => (typeof m.id === "number" && m.id > max ? m.id : max), 0);
}

// Tell the page around the widget iframe (the business's site) what to do
function postToSite(message) {
  if (window.parent !== window) window.parent.postMessage({ source: "nova-chat", ...message }, "*");
}

// The add-to-cart requests waiting for the site's answer (widget.js adds to the store's cart)
const cartRequests = new Map();
let cartRequestId = 0;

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
  const [mode, setMode] = useState("bot"); // "human": a person from the business answers
  const [text, setText] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  // The site around the widget: on the business's store the product cards add to its cart
  const [site, setSite] = useState(null);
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
        const strings = widgetStrings[b.language] || widgetStrings.en;
        postToSite({
          // false on the social plan: the site gets no chat button
          siteChat: b.site_chat !== false,
          type: "config", color: b.brand_color, avatarUrl: avatarSrc(b.avatar_url), name: b.bot_name || b.name,
          position: b.theme?.position, chatBg: b.theme?.chat_bg, bubble: b.theme?.bubble,
          // The greeting bubble next to the closed button, and up to two of the quick-reply buttons under it
          teaser: b.theme?.teaser === false ? null : {
            text: b.theme?.teaser_text || b.greeting || strings.greeting(b.name),
            replies: (b.quick_replies || []).slice(0, 2),
            dir: strings.dir,
            close: strings.close,
          },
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

  // The polling below reads the latest state through these
  const messagesRef = useRef(messages);
  const isLoadingRef = useRef(isLoading);
  const modeRef = useRef(mode);
  useEffect(() => {
    messagesRef.current = messages;
    isLoadingRef.current = isLoading;
    modeRef.current = mode;
  }, [messages, isLoading, mode]);

  // New messages from the team (the owner answers in the dashboard), while the chat is open
  useEffect(() => {
    if (!conversationId) return undefined;
    let stopped = false;
    let timer;
    async function poll() {
      // skip while a message is being sent, or the page is in a hidden tab
      if (!isLoadingRef.current && document.visibilityState === "visible") {
        try {
          const updates = await chatService.getUpdates(slug, conversationId, lastSavedId(messagesRef.current));
          if (stopped) return;
          setMode(updates.mode);
          if (updates.messages.length) setMessages((prev) => mergeMessages(prev, updates.messages));
        } catch { /* try again next time */ }
      }
      if (!stopped) timer = setTimeout(poll, modeRef.current === "human" ? POLL_HUMAN_MS : POLL_BOT_MS);
    }
    timer = setTimeout(poll, POLL_HUMAN_MS);
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [slug, conversationId]);

  // Messages from the widget on the site: it opened the chat (cursor into the input),
  // or the customer clicked a question under the greeting bubble (send it to the bot)
  const sendTextRef = useRef(null);
  useEffect(() => {
    sendTextRef.current = sendText;
  });
  useEffect(() => {
    function onMessage(e) {
      if (e.source !== window.parent || e.data?.source !== "nova-widget") return;
      if (e.data.type === "opened") inputRef.current?.focus();
      if (e.data.type === "site") setSite({ platform: e.data.platform || null });
      if (e.data.type === "cart-result") {
        cartRequests.get(e.data.id)?.(Boolean(e.data.ok));
        cartRequests.delete(e.data.id);
      }
      if (e.data.type === "ask" && typeof e.data.text === "string") sendTextRef.current?.(e.data.text.slice(0, 200));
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
    const tempId = `temp-${Date.now()}`;
    setMessages((prev) => [...prev, { id: tempId, role: "user", content }]);

    try {
      let id = conversationId;
      if (!id) {
        id = (await chatService.createConversation(slug)).id;
        setConversationId(id);
        storage.set(storageKey, id);
      }
      // assistant_message is null while a person from the team answers
      const { user_message, assistant_message, mode: newMode } = await chatService.sendMessage(slug, id, content);
      setMessages((prev) => mergeMessages(prev.filter((m) => m.id !== tempId), [user_message, assistant_message]));
      if (newMode) setMode(newMode);
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== tempId));
      setText(content);
      // 403: the business used up this month's chats
      setError(err.response?.status === 403 ? t.chatLimit : err.response?.status === 502 ? t.botBusy : getErrorMessage(err));
    } finally {
      setIsLoading(false);
      inputRef.current?.focus();
    }
  }

  // Adds to the store's cart through the widget on the store's own page (only there is its cart reachable):
  // Shopify / WooCommerce directly, any other store through a product's own "add to cart" link
  const cart = isEmbed && site ? {
    direct: Boolean(site.platform && site.platform === business?.shop?.platform),
    add: (variantId) => new Promise((resolve) => {
      const id = ++cartRequestId;
      cartRequests.set(id, resolve);
      postToSite({ type: "add-to-cart", id, variantId: String(variantId), quantity: 1 });
      setTimeout(() => { if (cartRequests.delete(id)) resolve(false); }, 10000);
    }),
    open: () => postToSite({ type: "open-cart" }),
    openLink: (url) => postToSite({ type: "open-store-link", url }),
  } : null;

  // "Similar items" under a card: shown as a new set of cards (not saved in the conversation)
  async function showSimilar(productId) {
    try {
      const card = await chatService.getSimilar(slug, productId);
      if (card.items.length) {
        setMessages((prev) => [...prev, { id: `similar-${productId}-${Date.now()}`, role: "assistant", content: "", cards: [card] }]);
      }
    } catch (err) {
      setError(getErrorMessage(err));
    }
  }

  // A question with buttons counts as answered when the customer's next message is one of its options
  const answers = {};
  messages.forEach((m, i) => {
    const choices = m.cards?.find((c) => c.type === "choices");
    const next = messages[i + 1];
    if (choices && next?.role === "user" && choices.options.some((o) => o.label === next.content.trim())) {
      answers[m.id] = next.content.trim();
      answers[next.id] = "folded"; // shown inside the folded question instead
    }
  });
  const lastId = messages.at(-1)?.id;

  function newChat() {
    storage.set(storageKey, null);
    setConversationId(null);
    setMessages([]);
    setMode("bot");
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

        {messages.map((m) => answers[m.id] === "folded" ? null : (
          <div key={m.id} className={`message ${m.role === "user" ? "user" : "assistant"} ${m.role}`}>
            {m.content && (
              <div className="bubble" dir="auto">
                {/* a reply typed by a person from the business, not the bot */}
                {m.role === "owner" && <span className="from-team">{t.team(business?.name || "")}</span>}
                {m.role === "user" ? m.content : <Markdown components={MARKDOWN_COMPONENTS} disallowedElements={NO_IMAGES}>{m.content}</Markdown>}
              </div>
            )}
            {m.cards?.map((card, i) => card.type === "products" ? (
              <ProductCards key={i} card={card} t={t} lang={business?.language} cart={cart} onSimilar={showSimilar} />
            ) : card.type === "choices" ? (
              <Choices key={i} card={card} answer={answers[m.id]} active={m.id === lastId && !isLoading}
                       onChoose={sendText} />
            ) : null)}
          </div>
        ))}

        {isLoading && mode !== "human" && (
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
        {mode === "human" && <div className="human-note" dir="auto"><span className="online-dot" />{t.humanMode}</div>}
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
// A picture loads by itself: a tricked bot could send the chat's text to a stranger inside its address
const NO_IMAGES = ["img"];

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
