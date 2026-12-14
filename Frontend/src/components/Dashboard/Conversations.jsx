import { useEffect, useState } from "react";
import Markdown from "react-markdown";
import { useSearchParams } from "react-router-dom";
import { usePreferences } from "../../context/PreferencesContext";
import { getErrorMessage } from "../../services/api";
import { businessService, formatDate } from "../../services/businessService";

const PAGE = 50;

// Read-only view of what customers wrote and what the bot answered
export default function Conversations() {
  const { t } = usePreferences();
  const [searchParams, setSearchParams] = useSearchParams();
  const openId = searchParams.get("open");
  const [conversations, setConversations] = useState(null);
  const [messages, setMessages] = useState([]);
  const [error, setError] = useState("");
  const [hasMore, setHasMore] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);

  // One page at a time: one extra row says whether there is a next page
  function loadPage(offset) {
    return businessService.getConversations(offset, PAGE + 1).then((rows) => {
      setHasMore(rows.length > PAGE);
      return rows.slice(0, PAGE);
    });
  }

  useEffect(() => {
    loadPage(0).then(setConversations).catch((err) => setError(getErrorMessage(err)));
  }, []);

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

  useEffect(() => {
    if (!openId) return;
    businessService.getConversationMessages(openId).then(setMessages).catch((err) => setError(getErrorMessage(err)));
  }, [openId]);

  return (
    <>
      <h1>{t("conv.title")}</h1>
      {error && <div className="error">{error}</div>}
      {conversations === null ? (
        !error && <p className="muted">{t("dash.loading")}</p>
      ) : conversations.length === 0 ? (
        <div className="card empty">{t("conv.empty")}</div>
      ) : (
        <div className="conversations">
          <ul className="list card">
            {conversations.map((c) => (
              <li key={c.id}>
                <button className={c.id === openId ? "active" : ""} onClick={() => setSearchParams({ open: c.id })}>
                  <span className="conv-title">{c.title}</span>
                  <small>{formatDate(c.created_at)} · {t("conv.messages", c.message_count)}</small>
                </button>
              </li>
            ))}
            {hasMore && (
              <li>
                <button className="secondary load-more" onClick={loadMore} disabled={loadingMore}>
                  {loadingMore ? t("dash.loading") : t("conv.more")}
                </button>
              </li>
            )}
          </ul>

          <div className="thread card">
            {!openId ? (
              <p className="muted">{t("conv.choose")}</p>
            ) : (
              messages.map((m) => (
                <div key={m.id} className={`msg ${m.role}`} dir="auto">
                  <small>{t(`conv.${{ user: "customer", assistant: "assistant", owner: "team" }[m.role] || "assistant"}`)} · {formatDate(m.created_at)}</small>
                  {m.role === "user" ? <p>{m.content}</p> : <Markdown>{m.content}</Markdown>}
                  {m.cards?.map((c, i) => (
                    <p key={i} className="shown-cards">
                      {c.type === "products"
                        ? `🛍 ${t("conv.shownProducts")}: ${c.items.map((p) => p.title).join(", ")}`
                        : `☑ ${c.question} (${c.options.map((o) => o.label).join(" / ")})`}
                    </p>
                  ))}
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </>
  );
}
