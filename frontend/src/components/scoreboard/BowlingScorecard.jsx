export function BowlingScorecard({ bowlers = [] }) {
  return (
    <div className="kb-card overflow-hidden">
      <div className="flex items-center justify-between border-b border-slate-800/80 px-4 py-3">
        <h2 className="font-display text-sm font-bold uppercase tracking-wider text-white">
          Bowling Scorecard
        </h2>
        <span className="text-[11px] text-slate-400">{bowlers.length} bowlers</span>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-slate-800/60 bg-navy-900/50 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              <th className="px-4 py-2.5">Bowler</th>
              <th className="px-3 py-2.5 text-right">O</th>
              <th className="px-3 py-2.5 text-right">R</th>
              <th className="px-3 py-2.5 text-right">W</th>
              <th className="px-4 py-2.5 text-right">Econ</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/50">
            {bowlers.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-xs text-slate-500">
                  No bowling data recorded yet.
                </td>
              </tr>
            ) : (
              bowlers.map((b) => (
                <tr
                  key={b.name}
                  className={`transition ${
                    b.is_current ? "bg-electric-500/[0.06]" : "hover:bg-navy-700/20"
                  }`}
                >
                  <td className="px-4 py-2.5">
                    <div className="flex items-center gap-2">
                      <span
                        className={`font-medium ${
                          b.is_current ? "text-white" : "text-slate-300"
                        }`}
                      >
                        {b.name}
                      </span>
                      {b.is_current && (
                        <span
                          className="h-2 w-2 rounded-full bg-electric-500 animate-pulse"
                          aria-label="Current bowler"
                        />
                      )}
                    </div>
                  </td>
                  <td className="tabular px-3 py-2.5 text-right font-mono text-slate-300">
                    {b.overs}
                  </td>
                  <td className="tabular px-3 py-2.5 text-right font-mono text-slate-300">
                    {b.runs}
                  </td>
                  <td className="tabular px-3 py-2.5 text-right font-mono font-bold text-rose-400">
                    {b.wickets}
                  </td>
                  <td className="tabular px-4 py-2.5 text-right font-mono text-slate-300">
                    {b.economy.toFixed(2)}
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
