import { useEffect, useRef, useState } from "react";
import Markdown from "react-markdown";
import { chatService } from "../../services/chatService";
import Logo from "../Logo/Logo";
import "./ChatArea.css";

export default function ChatArea() {
  // The conversation lives only in memory: a page refresh starts a clean chat.
  const [conversationId, setConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [text, setText] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const bottomRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  async function send(e) {
    e.preventDefault();
    const content = text.trim();
    if (!content || isLoading) return;

    setError("");
    setText("");
    setIsLoading(true);
    // Show the user's message right away
    setMessages((prev) => [...prev, { id: `temp-${Date.now()}`, role: "user", content }]);

    try {
      let id = conversationId;
      if (!id) {
        id = (await chatService.createConversation()).id;
        setConversationId(id);
      }
      const { user_message, assistant_message } = await chatService.sendMessage(id, content);
      setMessages((prev) => [...prev.slice(0, -1), user_message, assistant_message]);
    } catch (err) {
      setMessages((prev) => prev.slice(0, -1));
      setText(content);
      setError(chatService.getErrorMessage(err));
    } finally {
      setIsLoading(false);
      inputRef.current?.focus();
    }
  }

  function newChat() {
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

  return (
    <div className="ChatArea">
      <div className="toolbar">
        <button className="new-chat" onClick={newChat} disabled={isLoading}>
          + New chat
        </button>
      </div>

      <div className="messages">
        {messages.length === 0 && !isLoading && (
          <div className="empty">
            <Logo size={72} animated className="logo" />
            <h1>How can I help you today?</h1>
          </div>
        )}

        {messages.map((m) => (
          <div key={m.id} className={`message ${m.role}`}>
            <div className="bubble" dir="auto">
              {m.role === "assistant" ? <Markdown>{m.content}</Markdown> : m.content}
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
        {error && <div className="error">{error}</div>}
        <div className="input-row">
          <textarea
            ref={inputRef}
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Message Nova…"
            rows={1}
            dir="auto"
            autoFocus
          />
          <button type="submit" disabled={!text.trim() || isLoading} aria-label="Send">
            ➤
          </button>
        </div>
      </form>
    </div>
  );
}
