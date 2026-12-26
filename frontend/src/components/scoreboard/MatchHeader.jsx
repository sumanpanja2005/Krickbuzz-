import { MapPin, Radio, TrendingUp } from "lucide-react";
import { ConnectionBadge } from "../common/ConnectionBadge";
import { formatBallBadge, getTeamGradient, getTeamInitials } from "../../utils/format";

export function MatchHeader({ match, wsStatus, lastSeq, onReconnect, recentBalls = [] }) {
  if (!match) return null;

  const currentInn =
    match.innings?.find((i) => i.innings_number === match.current_innings) ||
    match.innings?.[match.innings.length - 1];

  const isLive = match.status === "live";
  const battingTeam = currentInn?.batting_team || match.team_a;
  const bowlingTeam = currentInn?.bowling_team || match.team_b;

  const lastSix = recentBalls.slice(-8);

  return (
    <section className="kb-card relative overflow-hidden p-5 sm:p-7">
      {/* Subtle broadcast glow */}
      <div className="pointer-events-none absolute -right-24 -top-24 h-64 w-64 rounded-full bg-electric-500/10 blur-3xl" />

      {/* Top metadata row */}
      <div className="relative flex flex-wrap items-center justify-between gap-3 border-b border-slate-800/80 pb-4">
        <div className="flex flex-wrap items-center gap-2.5">
          {isLive ? (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-rose-500/40 bg-rose-500/15 px-3 py-1 text-xs font-bold uppercase tracking-wider text-rose-400">
              <Radio className="h-3.5 w-3.5 animate-pulse" />
              Live • Innings {match.current_innings}
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-700 bg-slate-800 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-slate-300">
              {match.status}
            </span>
          )}
          <span className="text-xs font-medium text-slate-400">{match.title || "T20 Match"}</span>
          {match.venue && (
            <span className="hidden items-center gap-1 text-xs text-slate-500 sm:inline-flex">
              <MapPin className="h-3 w-3" />
              {match.venue}
            </span>
          )}
        </div>
        <ConnectionBadge status={wsStatus} lastSeq={lastSeq} onReconnect={onReconnect} />
      </div>

      {/* Main score area */}
      <div className="relative mt-5 grid grid-cols-1 items-center gap-6 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <div className="flex items-center gap-4">
            <div
              className={`flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br ${getTeamGradient(
                battingTeam
              )} font-display text-lg font-extrabold text-white shadow-lg sm:h-16 sm:w-16 sm:text-xl`}
            >
              {getTeamInitials(battingTeam)}
            </div>
            <div>
              <p className="text-sm font-medium text-slate-400">
                {battingTeam} <span className="text-slate-600">vs</span> {bowlingTeam}
              </p>
              <div className="mt-0.5 flex flex-wrap items-baseline gap-3">
                <h1 className="tabular font-display text-4xl font-extrabold tracking-tight text-white sm:text-5xl">
                  {currentInn?.total_runs ?? 0}
                  <span className="text-slate-500">/</span>
                  {currentInn?.wickets ?? 0}
                </h1>
                <span className="tabular font-mono text-lg font-semibold text-electric-400 sm:text-xl">
                  ({currentInn?.overs ?? "0.0"} ov)
                </span>
              </div>
              {match.result_text && (
                <p className="mt-1 text-xs font-semibold text-amber-300">{match.result_text}</p>
              )}
              {currentInn?.target && (
                <p className="mt-1 text-xs font-semibold text-sky-300">
                  Target {currentInn.target} • Need{" "}
                  {Math.max(0, currentInn.target - (currentInn.total_runs ?? 0))} off{" "}
                  {Math.max(0, match.total_overs * 6 - (currentInn.legal_balls ?? 0))} balls
                </p>
              )}
            </div>
          </div>

          {/* Earlier innings pill */}
          {match.innings?.length > 1 && (
            <div className="mt-4 flex flex-wrap gap-2">
              {match.innings
                .filter((i) => i.innings_number !== match.current_innings)
                .map((inn) => (
                  <span
                    key={inn.id}
                    className="rounded-lg border border-slate-700/70 bg-navy-900/70 px-3 py-1 text-xs text-slate-300"
                  >
                    <strong className="text-white">{inn.batting_team}:</strong>{" "}
                    <span className="tabular font-mono">
                      {inn.total_runs}/{inn.wickets} ({inn.overs})
                    </span>
                  </span>
                ))}
            </div>
          )}
        </div>

        {/* Right metrics */}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:col-span-5 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-800 bg-navy-900/80 p-3">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              <TrendingUp className="h-3.5 w-3.5 text-electric-400" />
              CRR
            </div>
            <p className="tabular mt-1 font-mono text-xl font-bold text-white">
              {(currentInn?.run_rate ?? 0).toFixed(2)}
            </p>
          </div>
          <div className="rounded-xl border border-slate-800 bg-navy-900/80 p-3">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              {currentInn?.required_run_rate != null ? "RRR" : "Partnership"}
            </div>
            <p className="tabular mt-1 font-mono text-xl font-bold text-white">
              {currentInn?.required_run_rate != null
                ? currentInn.required_run_rate.toFixed(2)
                : `${match.current_partnership?.runs ?? 0} (${match.current_partnership?.balls ?? 0})`}
            </p>
          </div>
          <div className="rounded-xl border border-slate-800 bg-navy-900/80 p-3">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Boundaries
            </div>
            <p className="tabular mt-1 font-mono text-sm font-bold text-slate-100">
              <span className="text-sky-400">{currentInn?.fours ?? 0}×4</span>
              <span className="mx-1.5 text-slate-600">•</span>
              <span className="text-purple-400">{currentInn?.sixes ?? 0}×6</span>
            </p>
          </div>
          <div className="rounded-xl border border-slate-800 bg-navy-900/80 p-3">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Extras
            </div>
            <p className="tabular mt-1 font-mono text-sm font-bold text-amber-300">
              {currentInn?.extras_total ?? 0}{" "}
              <span className="text-[11px] font-normal text-slate-400">
                (wd {currentInn?.wides ?? 0}, nb {currentInn?.no_balls ?? 0})
              </span>
            </p>
          </div>
        </div>
      </div>

      {/* Recent deliveries ticker */}
      <div className="relative mt-5 flex flex-wrap items-center gap-2 border-t border-slate-800/80 pt-4">
        <span className="mr-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
          Recent Balls
        </span>
        {lastSix.length === 0 ? (
          <span className="text-xs text-slate-500">Waiting for first delivery...</span>
        ) : (
          lastSix.map((ball) => {
            const badge = formatBallBadge(ball);
            return (
              <span
                key={ball.seq}
                title={`${ball.over}.${ball.ball} — ${ball.commentary}`}
                className={`tabular inline-flex h-8 min-w-[2rem] items-center justify-center rounded-full border px-2 font-mono text-xs font-semibold transition ${badge.cls}`}
              >
                {badge.label}
              </span>
            );
          })
        )}
      </div>
    </section>
  );
}
