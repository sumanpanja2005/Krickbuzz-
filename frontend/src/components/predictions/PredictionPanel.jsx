import { useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, Lock, Target, Trophy } from "lucide-react";
import { api, extractErrorMessage } from "../../services/api";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";

const BUCKETS = [
  { id: "0-5", label: "0–5 Runs", desc: "Tight bowling over" },
  { id: "6-10", label: "6–10 Runs", desc: "Balanced scoring over" },
  { id: "11+", label: "11+ Runs", desc: "Big hitting over" },
];

export function PredictionPanel({
  matchId = "demo",
  currentInnings = 1,
  currentOverNumber = 0,
  legalBallsInOver = 0,
  totalOvers = 20,
  predictions = [],
  onSubmitted,
  compact = false,
}) {
  const { isAuthenticated } = useAuth();
  const { showToast } = useToast();
  const [selectedBucket, setSelectedBucket] = useState("6-10");
  const [submitting, setSubmitting] = useState(false);

  // Target the next open over (if current over hasn't started yet, it's open; otherwise next over)
  const targetOver = legalBallsInOver === 0 && !predictions.some((p) => p.innings === currentInnings && p.over === currentOverNumber && p.status === "scored")
    ? currentOverNumber
    : currentOverNumber + 1;

  const isMatchOver = targetOver >= totalOvers;
  const existingForTarget = predictions.find(
    (p) => p.innings === currentInnings && p.over === targetOver
  );

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!isAuthenticated || existingForTarget || isMatchOver) return;
    setSubmitting(true);
    try {
      const res = await api.post(`/api/matches/${encodeURIComponent(matchId)}/predictions`, {
        innings: currentInnings,
        over: targetOver,
        bucket: selectedBucket,
      });
      showToast(
        `Prediction locked in: ${selectedBucket} runs for Over ${targetOver + 1}!`,
        "success"
      );
      onSubmitted?.(res.data);
    } catch (err) {
      showToast(extractErrorMessage(err, "Could not submit prediction"), "error");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="kb-card overflow-hidden">
      <div className="flex items-center justify-between border-b border-slate-800/80 px-4 py-3">
        <div className="flex items-center gap-2">
          <Target className="h-4 w-4 text-electric-400" />
          <h2 className="font-display text-sm font-bold uppercase tracking-wider text-white">
            Predict Over {isMatchOver ? "—" : targetOver + 1}
          </h2>
        </div>
        <span className="rounded-full border border-slate-700 bg-navy-900 px-2.5 py-0.5 text-[11px] font-medium text-slate-300">
          Innings {currentInnings}
        </span>
      </div>

      <div className="p-4">
        <p className="text-xs text-slate-400">
          Exact bucket: <strong className="text-electric-400">+10 pts</strong> • Adjacent:{" "}
          <strong className="text-sky-400">+3 pts</strong> • Locks when Over {targetOver + 1} begins.
        </p>

        {!isAuthenticated ? (
          <div className="mt-4 rounded-xl border border-slate-700/70 bg-navy-900/70 p-4 text-center">
            <p className="text-sm text-slate-300">Log in to predict over runs and climb the leaderboard.</p>
            <div className="mt-3 flex justify-center gap-2">
              <Link to="/login" className="kb-btn-primary py-2 text-xs">
                Log in to Predict
              </Link>
              <Link to="/signup" className="kb-btn-secondary py-2 text-xs">
                Sign up
              </Link>
            </div>
          </div>
        ) : existingForTarget ? (
          <div className="mt-4 flex items-center gap-3 rounded-xl border border-electric-500/30 bg-electric-500/10 p-3.5">
            <CheckCircle2 className="h-5 w-5 shrink-0 text-electric-400" />
            <div>
              <p className="text-sm font-semibold text-white">
                Predicted <span className="text-electric-400">{existingForTarget.bucket} runs</span>{" "}
                for Over {targetOver + 1}
              </p>
              <p className="text-xs text-slate-300">
                Locked in • Scores automatically when the over finishes.
              </p>
            </div>
          </div>
        ) : isMatchOver ? (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-slate-700 bg-navy-900/70 p-3.5 text-sm text-slate-400">
            <Lock className="h-4 w-4" /> All overs in this innings have started.
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="mt-4 space-y-3">
            <div className="grid grid-cols-3 gap-2">
              {BUCKETS.map((b) => {
                const active = selectedBucket === b.id;
                return (
                  <button
                    key={b.id}
                    type="button"
                    onClick={() => setSelectedBucket(b.id)}
                    aria-pressed={active}
                    className={`rounded-xl border px-2 py-3 text-center transition ${
                      active
                        ? "border-electric-500 bg-electric-500/15 text-electric-400 shadow-glow-sm"
                        : "border-slate-700/80 bg-navy-900/70 text-slate-300 hover:border-slate-500"
                    }`}
                  >
                    <p className="font-mono text-sm font-bold">{b.label.split(" ")[0]}</p>
                    {!compact && (
                      <p className="mt-0.5 text-[10px] text-slate-400">{b.desc}</p>
                    )}
                  </button>
                );
              })}
            </div>
            <button type="submit" disabled={submitting} className="kb-btn-primary w-full">
              {submitting ? "Submitting..." : `Lock Prediction (${selectedBucket})`}
            </button>
          </form>
        )}

        {/* Recent user predictions */}
        {!compact && predictions.length > 0 && (
          <div className="mt-5 border-t border-slate-800/80 pt-4">
            <h3 className="mb-2.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
              <Trophy className="h-3.5 w-3.5 text-amber-400" />
              Your Prediction History
            </h3>
            <div className="space-y-2">
              {predictions.slice(0, 10).map((p) => (
                <div
                  key={p.id}
                  className="flex items-center justify-between rounded-xl border border-slate-800 bg-navy-900/60 px-3 py-2 text-xs"
                >
                  <div>
                    <span className="font-semibold text-white">
                      Inn {p.innings} • Over {p.over + 1}
                    </span>
                    <span className="ml-2 rounded bg-navy-700 px-1.5 py-0.5 font-mono text-slate-200">
                      {p.bucket}
                    </span>
                  </div>
                  {p.status === "scored" ? (
                    <div className="flex items-center gap-2">
                      <span className="text-slate-400">Actual: {p.actual_runs}</span>
                      <span
                        className={`rounded-full px-2 py-0.5 font-mono font-bold ${
                          p.points === 10
                            ? "bg-electric-500/20 text-electric-400"
                            : p.points === 3
                            ? "bg-sky-500/20 text-sky-400"
                            : "bg-slate-800 text-slate-400"
                        }`}
                      >
                        +{p.points}
                      </span>
                    </div>
                  ) : (
                    <span className="rounded-full bg-amber-500/15 px-2 py-0.5 text-[11px] font-medium text-amber-300">
                      Pending
                    </span>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
