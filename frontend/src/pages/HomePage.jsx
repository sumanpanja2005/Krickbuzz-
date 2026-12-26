import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  Bot,
  MessageSquare,
  Radio,
  Target,
  Trophy,
  Zap,
} from "lucide-react";
import { api } from "../services/api";
import { useMatchWebSocket } from "../hooks/useMatchWebSocket";
import { formatBallBadge, getTeamGradient, getTeamInitials } from "../utils/format";
import { Spinner } from "../components/common/Spinner";
import { ConnectionBadge } from "../components/common/ConnectionBadge";

export function HomePage() {
  const [match, setMatch] = useState(null);
  const [recentBalls, setRecentBalls] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadMatch = useCallback(async () => {
    try {
      const res = await api.get("/api/matches/demo");
      setMatch(res.data);
      setRecentBalls(res.data.recent_balls || []);
      setError(null);
    } catch {
      setError("Could not reach Krikbuzz Live backend. Make sure FastAPI is running.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadMatch();
  }, [loadMatch]);

  const handleBall = useCallback((ball) => {
    setRecentBalls((prev) => {
      if (prev.some((b) => b.seq === ball.seq)) return prev;
      return [...prev, ball].slice(-12);
    });
    setMatch((prev) => {
      if (!prev) return prev;
      const innings = (prev.innings || []).map((inn) => {
        if (inn.innings_number !== ball.innings) return inn;
        const nextLegal = ball.legalBalls ?? inn.legal_balls + (ball.isLegal ? 1 : 0);
        const overs = `${Math.floor(nextLegal / 6)}.${nextLegal % 6}`;
        const runRate = nextLegal > 0 ? ball.totalRuns / (nextLegal / 6) : 0;
        return {
          ...inn,
          total_runs: ball.totalRuns,
          wickets: ball.wickets ?? inn.wickets,
          legal_balls: nextLegal,
          overs,
          run_rate: Number(runRate.toFixed(2)),
        };
      });
      return {
        ...prev,
        current_innings: ball.innings,
        last_seq: ball.seq,
        innings,
      };
    });
  }, []);

  const { status: wsStatus, lastSeq, reconnectNow } = useMatchWebSocket({
    matchId: "demo",
    initialSeq: match?.last_seq || 0,
    enabled: Boolean(match),
    onBall: handleBall,
  });

  const currentInn =
    match?.innings?.find((i) => i.innings_number === match.current_innings) ||
    match?.innings?.[match.innings.length - 1];

  return (
    <div className="space-y-8">
      {/* Hero section */}
      <section className="relative overflow-hidden rounded-3xl border border-slate-800/80 bg-gradient-to-br from-navy-800 via-navy-900 to-navy-950 p-6 sm:p-10">
        <div className="pointer-events-none absolute -right-20 -top-20 h-72 w-72 rounded-full bg-electric-500/15 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 left-12 h-64 w-64 rounded-full bg-sky-500/10 blur-3xl" />

        <div className="relative max-w-2xl">
          <div className="inline-flex items-center gap-2 rounded-full border border-electric-500/30 bg-electric-500/10 px-3 py-1 text-xs font-semibold text-electric-400">
            <Zap className="h-3.5 w-3.5" />
            Real-Time WebSocket + Google Gemini AI
          </div>
          <h1 className="mt-4 font-display text-3xl font-extrabold tracking-tight text-white sm:text-5xl">
            Every Ball. Every Stat.{" "}
            <span className="bg-gradient-to-r from-electric-400 to-emerald-400 bg-clip-text text-transparent">
              Zero Delay.
            </span>
          </h1>
          <p className="mt-3 text-sm leading-relaxed text-slate-400 sm:text-base">
            Follow live ball-by-ball cricket with sub-second native WebSocket streaming,
            race-safe replay recovery, over predictions, AI commentary, moderated fan chat,
            and database-verified answers.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link to="/match/demo" className="kb-btn-primary">
              <Activity className="h-4 w-4" />
              Open Live Match Centre
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link to="/predictions" className="kb-btn-secondary">
              <Target className="h-4 w-4" />
              Predict Next Over
            </Link>
          </div>
        </div>
      </section>

      {/* Featured Live Demo Match */}
      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="font-display text-lg font-bold text-white">Featured Live Match</h2>
          {match && (
            <ConnectionBadge status={wsStatus} lastSeq={lastSeq} onReconnect={reconnectNow} />
          )}
        </div>

        {loading ? (
          <div className="kb-card p-8">
            <Spinner label="Connecting to live match..." />
          </div>
        ) : error ? (
          <div className="kb-card border-rose-500/30 p-6 text-center">
            <p className="text-sm text-rose-300">{error}</p>
            <button onClick={loadMatch} className="kb-btn-secondary mt-4 text-xs">
              Retry Connection
            </button>
          </div>
        ) : (
          <Link
            to="/match/demo"
            className="kb-card group block overflow-hidden p-5 transition hover:border-electric-500/50 hover:shadow-glow sm:p-7"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-rose-500/40 bg-rose-500/15 px-3 py-1 text-xs font-bold uppercase tracking-wider text-rose-400">
                <Radio className="h-3.5 w-3.5 animate-pulse" />
                Live • {match.match_identifier.toUpperCase()}
              </span>
              <span className="text-xs font-medium text-slate-400">
                {match.venue || "Live Broadcast"}
              </span>
            </div>

            <div className="mt-5 grid grid-cols-1 items-center gap-6 md:grid-cols-12">
              <div className="flex items-center gap-4 md:col-span-6">
                <div
                  className={`flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br ${getTeamGradient(
                    currentInn?.batting_team || match.team_a
                  )} font-display text-lg font-extrabold text-white`}
                >
                  {getTeamInitials(currentInn?.batting_team || match.team_a)}
                </div>
                <div>
                  <p className="text-sm font-medium text-slate-300">
                    {match.team_a} <span className="text-slate-600">vs</span> {match.team_b}
                  </p>
                  <div className="mt-0.5 flex items-baseline gap-2.5">
                    <span className="tabular font-display text-3xl font-extrabold text-white sm:text-4xl">
                      {currentInn?.total_runs ?? 0}/{currentInn?.wickets ?? 0}
                    </span>
                    <span className="tabular font-mono text-base font-semibold text-electric-400">
                      ({currentInn?.overs ?? "0.0"} / {match.total_overs} ov)
                    </span>
                  </div>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-4 md:col-span-6 md:justify-end">
                <div className="text-left md:text-right">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Run Rate
                  </p>
                  <p className="tabular font-mono text-2xl font-bold text-white">
                    {(currentInn?.run_rate ?? 0).toFixed(2)}
                  </p>
                </div>
                <span className="kb-btn-primary group-hover:shadow-glow-sm">
                  Enter Match Centre
                  <ArrowRight className="h-4 w-4 transition group-hover:translate-x-0.5" />
                </span>
              </div>
            </div>

            {/* Recent deliveries */}
            <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-slate-800/80 pt-4">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Recent:
              </span>
              {recentBalls.slice(-8).length === 0 ? (
                <span className="text-xs text-slate-500">Match warming up...</span>
              ) : (
                recentBalls.slice(-8).map((b) => {
                  const badge = formatBallBadge(b);
                  return (
                    <span
                      key={b.seq}
                      className={`tabular inline-flex h-7 min-w-[1.75rem] items-center justify-center rounded-full border px-1.5 font-mono text-xs font-bold ${badge.cls}`}
                    >
                      {badge.label}
                    </span>
                  );
                })
              )}
            </div>
          </Link>
        )}
      </section>

      {/* Feature cards */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          {
            to: "/predictions",
            title: "Over Predictions",
            desc: "Pick 0-5, 6-10, or 11+ runs before each over begins and score points.",
            icon: Target,
            color: "text-electric-400 bg-electric-500/10 border-electric-500/20",
          },
          {
            to: "/leaderboard",
            title: "Live Leaderboard",
            desc: "Watch rankings update automatically after every completed over.",
            icon: Trophy,
            color: "text-amber-400 bg-amber-500/10 border-amber-500/20",
          },
          {
            to: "/fanzone",
            title: "Moderated Fan Zone",
            desc: "Real-time fan chat protected by AI moderation and rate limiting.",
            icon: MessageSquare,
            color: "text-sky-400 bg-sky-500/10 border-sky-500/20",
          },
          {
            to: "/ask",
            title: "Ask the Match AI",
            desc: "Ask live questions answered strictly from verified PostgreSQL records.",
            icon: Bot,
            color: "text-purple-400 bg-purple-500/10 border-purple-500/20",
          },
        ].map(({ to, title, desc, icon: Icon, color }) => (
          <Link
            key={to}
            to={to}
            className="kb-card group p-5 transition hover:border-slate-600 hover:bg-navy-700/60"
          >
            <div className={`mb-3 inline-flex rounded-xl border p-2.5 ${color}`}>
              <Icon className="h-5 w-5" />
            </div>
            <h3 className="font-display text-base font-bold text-white group-hover:text-electric-400">
              {title}
            </h3>
            <p className="mt-1.5 text-xs leading-relaxed text-slate-400">{desc}</p>
          </Link>
        ))}
      </section>
    </div>
  );
}
