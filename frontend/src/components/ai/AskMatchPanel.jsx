import { useState } from "react";
import { Bot, Database, Send, Sparkles } from "lucide-react";
import { api, extractErrorMessage } from "../../services/api";

const SUGGESTED_QUESTIONS = [
  "Who is the top scorer?",
  "How many runs have been scored?",
  "How many wickets have fallen?",
  "Who is the current bowler?",
  "What is the current run rate?",
  "What happened in the previous over?",
];

export function AskMatchPanel({ matchId = "demo", compact = false }) {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [history, setHistory] = useState([]);

  const ask = async (q) => {
    const trimmed = q.trim();
    if (!trimmed || loading) return;
    setLoading(true);
    setQuestion("");
    setHistory((prev) => [...prev, { id: Date.now(), role: "user", text: trimmed }]);

    try {
      const res = await api.post(`/api/matches/${encodeURIComponent(matchId)}/ask`, {
        question: trimmed,
      });
      setHistory((prev) => [
        ...prev,
        {
          id: Date.now() + 1,
          role: "assistant",
          text: res.data.answer,
          grounded: res.data.grounded,
          source: res.data.source,
        },
      ]);
    } catch (err) {
      setHistory((prev) => [
        ...prev,
        {
          id: Date.now() + 1,
          role: "assistant",
          text: extractErrorMessage(err, "Unable to query match assistant right now."),
          grounded: false,
          source: "error",
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="kb-card flex flex-col overflow-hidden">
      <div className="flex items-center justify-between border-b border-slate-800/80 px-4 py-3">
        <div className="flex items-center gap-2">
          <Bot className="h-4 w-4 text-electric-400" />
          <h2 className="font-display text-sm font-bold uppercase tracking-wider text-white">
            Ask the Match
          </h2>
        </div>
        <span className="inline-flex items-center gap-1 rounded-full border border-sky-500/30 bg-sky-500/10 px-2.5 py-0.5 text-[10px] font-semibold text-sky-300">
          <Database className="h-3 w-3" /> Verified DB Only
        </span>
      </div>

      <div className="p-4">
        {/* Quick chips */}
        <div className="mb-3 flex flex-wrap gap-1.5">
          {(compact ? SUGGESTED_QUESTIONS.slice(0, 4) : SUGGESTED_QUESTIONS).map((q) => (
            <button
              key={q}
              type="button"
              disabled={loading}
              onClick={() => ask(q)}
              className="rounded-full border border-slate-700/80 bg-navy-900/80 px-3 py-1 text-xs text-slate-300 transition hover:border-electric-500/50 hover:text-electric-400 disabled:opacity-50"
            >
              {q}
            </button>
          ))}
        </div>

        {/* Thread */}
        <div
          className={`space-y-3 overflow-y-auto rounded-xl border border-slate-800/70 bg-navy-950/60 p-3 ${
            compact ? "max-h-60" : "min-h-[280px] max-h-[420px]"
          }`}
        >
          {history.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-8 text-center">
              <Sparkles className="mb-2 h-6 w-6 text-electric-500/70" />
              <p className="text-sm font-medium text-slate-300">
                Ask any verified question about the match.
              </p>
              <p className="mt-1 max-w-sm text-xs text-slate-500">
                Answers are computed directly from PostgreSQL match records — unsupported questions are refused.
              </p>
            </div>
          ) : (
            history.map((item) => (
              <div
                key={item.id}
                className={`flex ${item.role === "user" ? "justify-end" : "justify-start"}`}
              >
                <div
                  className={`max-w-[85%] rounded-2xl px-3.5 py-2.5 text-sm ${
                    item.role === "user"
                      ? "bg-electric-500/15 text-white border border-electric-500/30"
                      : item.grounded
                      ? "bg-navy-800 text-slate-100 border border-slate-700"
                      : "bg-amber-500/10 text-amber-200 border border-amber-500/30"
                  }`}
                >
                  <p className="leading-relaxed">{item.text}</p>
                  {item.role === "assistant" && item.source && (
                    <p className="mt-1 text-[10px] uppercase tracking-wider text-slate-500">
                      Source: {item.source}
                    </p>
                  )}
                </div>
              </div>
            ))
          )}
          {loading && (
            <div className="text-xs italic text-slate-400">Querying verified match records...</div>
          )}
        </div>

        {/* Input */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            ask(question);
          }}
          className="mt-3 flex gap-2"
        >
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask e.g. Who is the best bowler?"
            aria-label="Ask a question about the match"
            className="kb-input flex-1 py-2"
          />
          <button
            type="submit"
            disabled={!question.trim() || loading}
            className="kb-btn-primary shrink-0 px-3.5 py-2"
            aria-label="Submit question"
          >
            <Send className="h-4 w-4" />
          </button>
        </form>
      </div>
    </div>
  );
}
