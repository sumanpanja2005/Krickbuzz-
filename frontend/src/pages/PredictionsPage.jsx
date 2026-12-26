import { useCallback, useEffect, useState } from "react";
import { Target } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { useMatchWebSocket } from "../hooks/useMatchWebSocket";
import { Spinner } from "../components/common/Spinner";
import { ConnectionBadge } from "../components/common/ConnectionBadge";
import { PredictionPanel } from "../components/predictions/PredictionPanel";

export function PredictionsPage() {
  const { isAuthenticated } = useAuth();
  const { showToast } = useToast();
  const [match, setMatch] = useState(null);
  const [predictions, setPredictions] = useState([]);
  const [loading, setLoading] = useState(true);

  const loadData = useCallback(async () => {
    try {
      const mRes = await api.get("/api/matches/demo");
      setMatch(mRes.data);
      if (isAuthenticated) {
        const pRes = await api.get("/api/matches/demo/predictions/me");
        setPredictions(pRes.data || []);
      } else {
        setPredictions([]);
      }
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const { status, lastSeq, reconnectNow } = useMatchWebSocket({
    matchId: "demo",
    initialSeq: match?.last_seq || 0,
    enabled: Boolean(match),
    onBall: () => loadData(),
    onLeaderboardUpdate: (evt) => {
      showToast(`Over ${evt.over + 1} completed (${evt.actualRuns} runs)! Points awarded.`, "success");
      loadData();
    },
  });

  if (loading || !match) {
    return <Spinner label="Loading prediction arena..." className="min-h-[50vh]" />;
  }

  const currentInn =
    match.innings?.find((i) => i.innings_number === match.current_innings) ||
    match.innings?.[0];
  const legalBallsInOver = (currentInn?.legal_balls ?? 0) % 6;

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 font-display text-2xl font-bold text-white">
            <Target className="h-6 w-6 text-electric-400" />
            Over Run Predictions
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            {match.team_a} vs {match.team_b} • Score: {currentInn?.total_runs ?? 0}/
            {currentInn?.wickets ?? 0} ({currentInn?.overs ?? "0.0"} ov)
          </p>
        </div>
        <ConnectionBadge status={status} lastSeq={lastSeq} onReconnect={reconnectNow} />
      </div>

      <PredictionPanel
        matchId="demo"
        currentInnings={match.current_innings}
        currentOverNumber={match.current_over_number}
        legalBallsInOver={legalBallsInOver}
        totalOvers={match.total_overs}
        predictions={predictions}
        onSubmitted={(pred) => setPredictions((prev) => [pred, ...prev])}
      />
    </div>
  );
}
