import { Award, Medal, Trophy } from "lucide-react";

export function LeaderboardTable({ leaderboard = [], userRank = null }) {
  return (
    <div className="space-y-4">
      {userRank && (
        <div className="kb-card flex flex-wrap items-center justify-between gap-4 border-electric-500/30 bg-gradient-to-r from-electric-500/10 to-navy-800 p-4">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-electric-500/20 font-mono text-lg font-extrabold text-electric-400">
              #{userRank.rank}
            </div>
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-electric-400">
                Your Current Rank
              </p>
              <p className="font-display text-base font-bold text-white">{userRank.name}</p>
            </div>
          </div>
          <div className="flex items-center gap-5 text-right">
            <div>
              <p className="text-[11px] uppercase text-slate-400">Points</p>
              <p className="tabular font-mono text-xl font-bold text-white">
                {userRank.total_points}
              </p>
            </div>
            <div>
              <p className="text-[11px] uppercase text-slate-400">Exact</p>
              <p className="tabular font-mono text-xl font-bold text-electric-400">
                {userRank.correct_predictions}
              </p>
            </div>
          </div>
        </div>
      )}

      <div className="kb-card overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-800/80 px-4 py-3">
          <div className="flex items-center gap-2">
            <Trophy className="h-4 w-4 text-amber-400" />
            <h2 className="font-display text-sm font-bold uppercase tracking-wider text-white">
              Live Predictor Standings
            </h2>
          </div>
          <span className="text-xs text-slate-400">{leaderboard.length} player(s)</span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-800/60 bg-navy-900/50 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                <th className="px-4 py-2.5">Rank</th>
                <th className="px-4 py-2.5">Player</th>
                <th className="px-3 py-2.5 text-right">Exact Hits</th>
                <th className="px-3 py-2.5 text-right">Played</th>
                <th className="px-4 py-2.5 text-right">Points</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/50">
              {leaderboard.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-12 text-center text-sm text-slate-500">
                    No predictions scored yet. Make a prediction to appear on the leaderboard!
                  </td>
                </tr>
              ) : (
                leaderboard.map((entry) => {
                  const isMe = userRank?.user_id === entry.user_id;
                  return (
                    <tr
                      key={entry.user_id}
                      className={`transition ${
                        isMe ? "bg-electric-500/[0.08]" : "hover:bg-navy-700/25"
                      }`}
                    >
                      <td className="px-4 py-3">
                        <span className="inline-flex items-center gap-1.5 font-mono font-bold text-slate-200">
                          {entry.rank === 1 && <Medal className="h-4 w-4 text-amber-400" />}
                          {entry.rank === 2 && <Medal className="h-4 w-4 text-slate-300" />}
                          {entry.rank === 3 && <Award className="h-4 w-4 text-orange-400" />}
                          #{entry.rank}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-2.5">
                          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-navy-700 text-xs font-bold text-electric-400">
                            {entry.avatar || entry.name?.slice(0, 2).toUpperCase()}
                          </span>
                          <span className="font-medium text-white">
                            {entry.name}
                            {isMe && (
                              <span className="ml-2 rounded bg-electric-500/20 px-1.5 py-0.5 text-[10px] font-bold uppercase text-electric-400">
                                You
                              </span>
                            )}
                          </span>
                        </div>
                      </td>
                      <td className="tabular px-3 py-3 text-right font-mono text-electric-400">
                        {entry.correct_predictions}
                      </td>
                      <td className="tabular px-3 py-3 text-right font-mono text-slate-400">
                        {entry.total_predictions}
                      </td>
                      <td className="tabular px-4 py-3 text-right font-mono text-base font-extrabold text-white">
                        {entry.total_points}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
