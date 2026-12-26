import { Bot } from "lucide-react";
import { AskMatchPanel } from "../components/ai/AskMatchPanel";

export function AskMatchPage() {
  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <div>
        <h1 className="flex items-center gap-2 font-display text-2xl font-bold text-white">
          <Bot className="h-6 w-6 text-electric-400" />
          Ask the Match AI
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Powered by Google Gemini grounded strictly in verified PostgreSQL match statistics.
          If data is unavailable, the assistant refuses to fabricate an answer.
        </p>
      </div>

      <AskMatchPanel matchId="demo" />
    </div>
  );
}
