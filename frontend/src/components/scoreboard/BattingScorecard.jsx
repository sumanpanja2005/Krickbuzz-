import { Star } from "lucide-react";

export function BattingScorecard({ batters = [] }) {
  return (
    <div className="kb-card overflow-hidden">
      <div className="flex items-center justify-between border-b border-slate-800/80 px-4 py-3">
        <h2 className="font-display text-sm font-bold uppercase tracking-wider text-white">
          Batting Scorecard
        </h2>
        <span className="text-[11px] text-slate-400">{batters.length} batters</span>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-slate-800/60 bg-navy-900/50 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              <th className="px-4 py-2.5">Batter</th>
              <th className="px-3 py-2.5 text-right">R</th>
              <th className="px-3 py-2.5 text-right">B</th>
              <th className="px-3 py-2.5 text-right">4s</th>
              <th className="px-3 py-2.5 text-right">6s</th>
              <th className="px-4 py-2.5 text-right">SR</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/50">
            {batters.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-xs text-slate-500">
                  No batting data recorded yet.
                </td>
              </tr>
            ) : (
              batters.map((b) => (
                <tr
                  key={b.name}
                  className={`transition ${
                    b.is_striker
                      ? "bg-electric-500/[0.06]"
                      : b.is_on_crease
                      ? "bg-navy-700/30"
                      : "hover:bg-navy-700/20"
                  }`}
                >
                  <td className="px-4 py-2.5">
                    <div className="flex items-center gap-1.5">
                      <span
                        className={`font-medium ${
                          b.is_on_crease ? "text-white" : "text-slate-300"
                        }`}
                      >
                        {b.name}
                      </span>
                      {b.is_striker && (
                        <Star
                          className="h-3.5 w-3.5 fill-electric-400 text-electric-400"
                          aria-label="On strike"
                        />
                      )}
                    </div>
                    <p className="text-[11px] text-slate-500">
                      {b.is_out
                        ? b.dismissal || "out"
                        : b.is_on_crease
                        ? "not out"
                        : ""}
                    </p>
                  </td>
                  <td className="tabular px-3 py-2.5 text-right font-mono font-bold text-white">
                    {b.runs}
                  </td>
                  <td className="tabular px-3 py-2.5 text-right font-mono text-slate-400">
                    {b.balls}
                  </td>
                  <td className="tabular px-3 py-2.5 text-right font-mono text-sky-400">
                    {b.fours}
                  </td>
                  <td className="tabular px-3 py-2.5 text-right font-mono text-purple-400">
                    {b.sixes}
                  </td>
                  <td className="tabular px-4 py-2.5 text-right font-mono text-slate-300">
                    {b.strike_rate.toFixed(1)}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
