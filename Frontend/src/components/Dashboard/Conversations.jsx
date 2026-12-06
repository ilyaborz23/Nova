import { useEffect, useState } from "react";
import Markdown from "react-markdown";
import { useSearchParams } from "react-router-dom";
import { getErrorMessage } from "../../services/api";
import { businessService, formatDate } from "../../services/businessService";

// Read-only view of what customers wrote and what the bot answered
export default function Conversations() {
  const [searchParams, setSearchParams] = useSearchParams();
  const openId = searchParams.get("open");
  const [conversations, setConversations] = useState(null);
  const [messages, setMessages] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    businessService.getConversations().then(setConversations).catch((err) => setError(getErrorMessage(err)));
  }, []);

  useEffect(() => {
    if (!openId) return;
    businessService.getConversationMessages(openId).then(setMessages).catch((err) => setError(getErrorMessage(err)));
  }, [openId]);

  return (
    <>
      <h1>Conversations</h1>
      {error && <div className="error">{error}</div>}
      {conversations === null ? (
        !error && <p className="muted">Loading…</p>
      ) : conversations.length === 0 ? (
        <div className="card empty">No conversations yet. Customers' chats will appear here.</div>
      ) : (
        <div className="conversations">
          <ul className="list card">
            {conversations.map((c) => (
              <li key={c.id}>
                <button className={c.id === openId ? "active" : ""} onClick={() => setSearchParams({ open: c.id })}>
                  <span className="conv-title">{c.title}</span>
                  <small>{formatDate(c.created_at)} · {c.message_count} messages</small>
                </button>
              </li>
            ))}
          </ul>

          <div className="thread card">
            {!openId ? (
              <p className="muted">Choose a conversation.</p>
            ) : (
              messages.map((m) => (
                <div key={m.id} className={`msg ${m.role}`} dir="auto">
                  <small>{m.role === "user" ? "Customer" : "Assistant"} · {formatDate(m.created_at)}</small>
                  {m.role === "assistant" ? <Markdown>{m.content}</Markdown> : <p>{m.content}</p>}
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </>
  );
}
