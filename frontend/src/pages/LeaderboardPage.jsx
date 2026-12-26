import { useCallback, useEffect, useState } from "react";
import { RefreshCw, Trophy } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useMatchWebSocket } from "../hooks/useMatchWebSocket";
import { Spinner } from "../components/common/Spinner";
import { ConnectionBadge } from "../components/common/ConnectionBadge";
import { LeaderboardTable } from "../components/leaderboard/LeaderboardTable";

export function LeaderboardPage() {
  const { isAuthenticated } = useAuth();
  const [data, setData] = useState({ leaderboard: [], user_rank: null });
  const [loading, setLoading] = useState(true);

  const loadLeaderboard = useCallback(async () => {
    try {
      const res = await api.get("/api/matches/demo/leaderboard");
      setData(res.data || { leaderboard: [], user_rank: null });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadLeaderboard();
  }, [loadLeaderboard, isAuthenticated]);

  const { status, lastSeq, reconnectNow } = useMatchWebSocket({
    matchId: "demo",
    enabled: true,
    onLeaderboardUpdate: () => loadLeaderboard(),
  });

  if (loading) {
    return <Spinner label="Loading leaderboard..." className="min-h-[50vh]" />;
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 font-display text-2xl font-bold text-white">
            <Trophy className="h-6 w-6 text-amber-400" />
            Prediction Leaderboard
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Updates automatically after every over finishes and predictions are scored.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <ConnectionBadge status={status} lastSeq={lastSeq} onReconnect={reconnectNow} />
          <button onClick={loadLeaderboard} className="kb-btn-secondary py-1.5 text-xs">
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </div>

      <LeaderboardTable leaderboard={data.leaderboard} userRank={data.user_rank} />
    </div>
  );
}
