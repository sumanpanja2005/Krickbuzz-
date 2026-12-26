import { useMemo } from "react";
import { Sparkles } from "lucide-react";
import { formatBallBadge, formatTimeShort } from "../../utils/format";

export function CommentaryFeed({ balls = [] }) {
  // Group deliveries by (innings, over) newest first
  const groupedOvers = useMemo(() => {
    const map = new Map();
    const sorted = [...balls].sort((a, b) => b.seq - a.seq);
    for (const ball of sorted) {
      const key = `${ball.innings}-${ball.over}`;
      if (!map.has(key)) {
        map.set(key, {
          key,
          innings: ball.innings,
          over: ball.over,
          bowler: ball.bowler,
          runs: 0,
          wickets: 0,
          items: [],
        });
      }
      const group = map.get(key);
      group.items.push(ball);
      group.runs += Number(ball.runs ?? 0);
      if (ball.wicket) group.wickets += 1;
    }
    return Array.from(map.values());
  }, [balls]);

  return (
    <div className="kb-card overflow-hidden">
      <div className="flex items-center justify-between border-b border-slate-800/80 px-4 py-3">
        <h2 className="font-display text-sm font-bold uppercase tracking-wider text-white">
          Live Ball-by-Ball Commentary
        </h2>
        <span className="inline-flex items-center gap-1 rounded-full border border-electric-500/30 bg-electric-500/10 px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-electric-400">
          <Sparkles className="h-3 w-3" />
          AI Powered
        </span>
      </div>

      <div className="max-h-[560px] divide-y divide-slate-800/70 overflow-y-auto">
        {groupedOvers.length === 0 ? (
          <div className="px-4 py-12 text-center text-sm text-slate-500">
            Waiting for the live match simulator to bowl the first delivery...
          </div>
        ) : (
          groupedOvers.map((group) => (
            <div key={group.key} className="bg-navy-900/20">
              <div className="flex items-center justify-between bg-navy-900/80 px-4 py-2 text-xs">
                <span className="font-semibold text-slate-200">
                  Innings {group.innings} • Over {group.over + 1}
                  <span className="ml-2 font-normal text-slate-400">({group.bowler})</span>
                </span>
                <span className="tabular font-mono font-semibold text-electric-400">
                  {group.runs} runs{group.wickets > 0 ? ` • ${group.wickets} wkt` : ""}
                </span>
              </div>
              <div className="divide-y divide-slate-800/40">
                {group.items.map((ball) => {
                  const badge = formatBallBadge(ball);
                  const isBoundary =
                    (ball.batterRuns ?? ball.batter_runs) === 4 ||
                    (ball.batterRuns ?? ball.batter_runs) === 6;
                  const aiStatus = ball.aiCommentaryStatus || ball.ai_commentary_status;
                  return (
                    <article
                      key={ball.seq}
                      className={`flex items-start gap-3 px-4 py-3 transition ${
                        ball.wicket
                          ? "bg-rose-500/[0.06]"
                          : isBoundary
                          ? "bg-sky-500/[0.04]"
                          : "hover:bg-navy-700/25"
                      }`}
                    >
                      <div className="flex w-12 shrink-0 flex-col items-center gap-1">
                        <span className="tabular font-mono text-[11px] font-semibold text-slate-400">
                          {ball.over}.{ball.ball}
                        </span>
                        <span
                          className={`tabular inline-flex h-7 min-w-[1.75rem] items-center justify-center rounded-full border px-1.5 font-mono text-xs font-bold ${badge.cls}`}
                        >
                          {badge.label}
                        </span>
                      </div>

                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-xs font-semibold text-slate-300">
                            {ball.bowler} to {ball.batter}
                          </span>
                          <div className="flex items-center gap-2 text-[11px] text-slate-500">
                            {aiStatus === "ai" && (
                              <span className="inline-flex items-center gap-1 rounded bg-purple-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-purple-300">
                                <Sparkles className="h-2.5 w-2.5" /> Gemini
                              </span>
                            )}
                            <span className="tabular font-mono">#{ball.seq}</span>
                            <span>{formatTimeShort(ball.timestamp)}</span>
                          </div>
                        </div>
                        <p
                          className={`mt-1 text-sm leading-relaxed ${
                            ball.wicket
                              ? "font-semibold text-rose-300"
                              : isBoundary
                              ? "font-medium text-white"
                              : "text-slate-200"
                          }`}
                        >
                          {ball.commentary}
                        </p>
                      </div>
                    </article>
                  );
                })}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
