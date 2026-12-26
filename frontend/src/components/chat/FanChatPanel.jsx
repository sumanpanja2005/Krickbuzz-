import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, MessageSquare, Send, ShieldCheck } from "lucide-react";
import { api, extractErrorMessage } from "../../services/api";
import { useAuth } from "../../context/AuthContext";
import { formatTimeClock } from "../../utils/format";

export function FanChatPanel({ matchId = "demo", messages = [], onMessageSent, heightClass = "h-[460px]" }) {
  const { isAuthenticated, user } = useAuth();
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [feedback, setFeedback] = useState(null); // { type: 'error'|'warning', text }
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    const trimmed = text.trim();
    if (!trimmed || !isAuthenticated || sending) return;
    setSending(true);
    setFeedback(null);
    try {
      const res = await api.post(`/api/matches/${encodeURIComponent(matchId)}/chat`, {
        text: trimmed,
      });
      setText("");
      onMessageSent?.(res.data);
    } catch (err) {
      const status = err?.response?.status;
      if (status === 422) {
        setFeedback({
          type: "error",
          text: extractErrorMessage(err, "Message rejected by AI moderation policy."),
        });
      } else if (status === 429) {
        setFeedback({
          type: "warning",
          text: extractErrorMessage(err, "Slow down! Max 5 messages per 10 seconds."),
        });
      } else {
        setFeedback({
          type: "error",
          text: extractErrorMessage(err, "Could not send message."),
        });
      }
    } finally {
      setSending(false);
    }
  };

  return (
    <div className={`kb-card flex flex-col overflow-hidden ${heightClass}`}>
      <div className="flex items-center justify-between border-b border-slate-800/80 px-4 py-3">
        <div className="flex items-center gap-2">
          <MessageSquare className="h-4 w-4 text-electric-400" />
          <h2 className="font-display text-sm font-bold uppercase tracking-wider text-white">
            Live Fan Chat
          </h2>
        </div>
        <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[10px] font-semibold text-emerald-400">
          <ShieldCheck className="h-3 w-3" /> AI Moderated
        </span>
      </div>

      {/* Message list */}
      <div className="flex-1 space-y-3 overflow-y-auto px-4 py-3">
        {messages.length === 0 ? (
          <div className="flex h-full items-center justify-center text-center text-xs text-slate-500">
            No messages yet. Kick off the match conversation!
          </div>
        ) : (
          messages.map((msg) => {
            const isMine = user?.id && msg.user_id === user.id;
            return (
              <div
                key={msg.id}
                className={`flex items-start gap-2.5 ${isMine ? "flex-row-reverse" : ""}`}
              >
                <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-navy-700 text-[10px] font-bold text-electric-400">
                  {msg.user_avatar || msg.user_name?.slice(0, 2).toUpperCase() || "FN"}
                </div>
                <div
                  className={`max-w-[78%] rounded-2xl px-3.5 py-2 text-sm ${
                    isMine
                      ? "bg-electric-500/15 text-slate-100 border border-electric-500/30"
                      : "bg-navy-900/90 text-slate-200 border border-slate-800"
                  }`}
                >
                  <div className="mb-0.5 flex items-center gap-2 text-[11px]">
                    <span className={`font-semibold ${isMine ? "text-electric-400" : "text-slate-300"}`}>
                      {isMine ? "You" : msg.user_name}
                    </span>
                    <span className="text-slate-500">{formatTimeClock(msg.timestamp)}</span>
                  </div>
                  <p className="break-words leading-snug">{msg.text}</p>
                </div>
              </div>
            );
          })
        )}
        <div ref={bottomRef} />
      </div>

      {/* Feedback banner */}
      {feedback && (
        <div
          role="alert"
          className={`mx-3 mb-2 flex items-center gap-2 rounded-xl border px-3 py-2 text-xs font-medium ${
            feedback.type === "warning"
              ? "border-amber-500/40 bg-amber-500/10 text-amber-300"
              : "border-rose-500/40 bg-rose-500/10 text-rose-300"
          }`}
        >
          <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
          <span>{feedback.text}</span>
        </div>
      )}

      {/* Input */}
      <div className="border-t border-slate-800/80 bg-navy-900/70 p-3">
        {isAuthenticated ? (
          <form onSubmit={handleSubmit} className="flex items-center gap-2">
            <input
              type="text"
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Cheer on your team... (max 5 msgs / 10s)"
              maxLength={500}
              aria-label="Chat message"
              className="kb-input flex-1 py-2"
            />
            <button
              type="submit"
              disabled={!text.trim() || sending}
              aria-label="Send message"
              className="kb-btn-primary shrink-0 px-3.5 py-2"
            >
              <Send className="h-4 w-4" />
            </button>
          </form>
        ) : (
          <div className="flex items-center justify-between gap-2 text-xs text-slate-400">
            <span>Sign in to join the live Fan Zone chat.</span>
            <Link to="/login" className="font-semibold text-electric-400 hover:underline">
              Log in →
            </Link>
          </div>
        )}
      </div>
    </div>
  );
}
