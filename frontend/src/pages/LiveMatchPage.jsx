import { useCallback, useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { RefreshCw } from "lucide-react";
import { api, extractErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { useMatchWebSocket } from "../hooks/useMatchWebSocket";
import { Spinner } from "../components/common/Spinner";
import { MatchHeader } from "../components/scoreboard/MatchHeader";
import { BattingScorecard } from "../components/scoreboard/BattingScorecard";
import { BowlingScorecard } from "../components/scoreboard/BowlingScorecard";
import { RunsPerOverChart } from "../components/scoreboard/RunsPerOverChart";
import { CommentaryFeed } from "../components/commentary/CommentaryFeed";
import { PredictionPanel } from "../components/predictions/PredictionPanel";
import { FanChatPanel } from "../components/chat/FanChatPanel";
import { AskMatchPanel } from "../components/ai/AskMatchPanel";

export function LiveMatchPage() {
  const { matchId = "demo" } = useParams();
  const { isAuthenticated } = useAuth();
  const { showToast } = useToast();

  const [match, setMatch] = useState(null);
  const [balls, setBalls] = useState([]);
  const [predictions, setPredictions] = useState([]);
  const [chatMessages, setChatMessages] = useState([]);
  const [activeTab, setActiveTab] = useState("commentary"); // commentary | scorecard | chat | ai
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refreshTimerRef = useRef(null);

  const fetchMatchDetail = useCallback(async () => {
    const res = await api.get(`/api/matches/${encodeURIComponent(matchId)}`);
    setMatch(res.data);
    return res.data;
  }, [matchId]);

  const fetchUserPredictions = useCallback(async () => {
    if (!isAuthenticated) {
      setPredictions([]);
      return;
    }
    try {
      const res = await api.get(`/api/matches/${encodeURIComponent(matchId)}/predictions/me`);
      setPredictions(res.data || []);
    } catch {
      // ignore
    }
  }, [matchId, isAuthenticated]);

  const fetchChat = useCallback(async () => {
    try {
      const res = await api.get(`/api/matches/${encodeURIComponent(matchId)}/chat`);
      setChatMessages(res.data?.messages || []);
    } catch {
      // ignore
    }
  }, [matchId]);

  const initialLoad = useCallback(async () => {
    setLoading(true);
    try {
      const detail = await fetchMatchDetail();
      setBalls(detail.recent_balls || []);
      setError(null);
      await Promise.all([fetchUserPredictions(), fetchChat()]);
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to load live match data."));
    } finally {
      setLoading(false);
    }
  }, [fetchMatchDetail, fetchUserPredictions, fetchChat]);

  useEffect(() => {
    initialLoad();
    return () => {
      if (refreshTimerRef.current) clearTimeout(refreshTimerRef.current);
    };
  }, [initialLoad]);

  // Debounced refresh for accurate backend-computed batting/bowling scorecards
  const scheduleScorecardRefresh = useCallback(() => {
    if (refreshTimerRef.current) clearTimeout(refreshTimerRef.current);
    refreshTimerRef.current = setTimeout(() => {
      fetchMatchDetail().catch(() => {});
    }, 250);
  }, [fetchMatchDetail]);

  const handleBall = useCallback(
    (ball) => {
      setBalls((prev) => {
        if (prev.some((b) => b.seq === ball.seq)) return prev;
        return [...prev, ball].slice(-80);
      });
      // Immediately reflect headline score from WebSocket payload
      setMatch((prev) => {
        if (!prev) return prev;
        const innings = (prev.innings || []).map((inn) => {
          if (inn.innings_number !== ball.innings) return inn;
          const nextLegal = ball.legalBalls ?? inn.legal_balls + (ball.isLegal ? 1 : 0);
          return {
            ...inn,
            total_runs: ball.totalRuns,
            wickets: ball.wickets ?? inn.wickets,
            legal_balls: nextLegal,
            overs: `${Math.floor(nextLegal / 6)}.${nextLegal % 6}`,
            run_rate:
              nextLegal > 0 ? Number((ball.totalRuns / (nextLegal / 6)).toFixed(2)) : 0,
          };
        });
        return {
          ...prev,
          current_innings: ball.innings,
          last_seq: ball.seq,
          innings,
        };
      });
      scheduleScorecardRefresh();
    },
    [scheduleScorecardRefresh]
  );

  const handleCommentaryUpdate = useCallback((evt) => {
    setBalls((prev) =>
      prev.map((b) =>
        b.seq === evt.seq
          ? { ...b, commentary: evt.commentary, aiCommentaryStatus: evt.aiCommentaryStatus || "ai" }
          : b
      )
    );
  }, []);

  const handleChat = useCallback((msg) => {
    setChatMessages((prev) => {
      if (prev.some((m) => m.id === msg.id)) return prev;
      return [...prev, msg].slice(-120);
    });
  }, []);

  const handleLeaderboardUpdate = useCallback(
    (evt) => {
      showToast(
        `Over ${evt.over + 1} scored (${evt.actualRuns} runs)! Predictions updated.`,
        "success"
      );
      fetchUserPredictions();
    },
    [showToast, fetchUserPredictions]
  );

  const handleMatchState = useCallback(
    (evt) => {
      if (evt.resultText) showToast(evt.resultText, "info", 6000);
      fetchMatchDetail().catch(() => {});
    },
    [showToast, fetchMatchDetail]
  );

  const { status: wsStatus, lastSeq, reconnectNow } = useMatchWebSocket({
    matchId,
    initialSeq: match?.last_seq || 0,
    enabled: Boolean(match),
    onBall: handleBall,
    onCommentaryUpdate: handleCommentaryUpdate,
    onChat: handleChat,
    onLeaderboardUpdate: handleLeaderboardUpdate,
    onMatchState: handleMatchState,
  });

  if (loading) {
    return <Spinner label="Loading Live Match Centre..." className="min-h-[60vh]" />;
  }

  if (error || !match) {
    return (
      <div className="kb-card mx-auto mt-10 max-w-lg p-8 text-center">
        <p className="text-sm text-rose-300">{error || "Match not found."}</p>
        <button onClick={initialLoad} className="kb-btn-secondary mt-4">
          <RefreshCw className="h-4 w-4" />
          Retry
        </button>
      </div>
    );
  }

  const currentInn =
    match.innings?.find((i) => i.innings_number === match.current_innings) ||
    match.innings?.[match.innings.length - 1];
  const legalBallsInOver = (currentInn?.legal_balls ?? 0) % 6;

  return (
    <div className="space-y-6">
      <MatchHeader
        match={match}
        wsStatus={wsStatus}
        lastSeq={lastSeq}
        onReconnect={reconnectNow}
        recentBalls={balls}
      />

      {/* Mobile/Desktop tab switcher */}
      <div className="flex flex-wrap gap-2 border-b border-slate-800/80 pb-3">
        {[
          { id: "commentary", label: "Live Feed & Scorecards" },
          { id: "scorecard", label: "Full Scorecard & Chart" },
          { id: "chat", label: "Fan Chat" },
          { id: "ai", label: "Ask the Match AI" },
        ].map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`rounded-xl px-4 py-2 text-sm font-semibold transition ${
              activeTab === tab.id
                ? "bg-electric-500 text-navy-950 shadow-glow-sm"
                : "border border-slate-800 bg-navy-800/70 text-slate-300 hover:border-slate-600 hover:text-white"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Main grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-8">
          {activeTab === "commentary" && (
            <>
              <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
                <BattingScorecard batters={match.batting_scorecard} />
                <BowlingScorecard bowlers={match.bowling_scorecard} />
              </div>
              <CommentaryFeed balls={balls} />
            </>
          )}

          {activeTab === "scorecard" && (
            <>
              <RunsPerOverChart recentOvers={match.recent_overs} />
              <BattingScorecard batters={match.batting_scorecard} />
              <BowlingScorecard bowlers={match.bowling_scorecard} />
            </>
          )}

          {activeTab === "chat" && (
            <FanChatPanel
              matchId={match.match_identifier}
              messages={chatMessages}
              onMessageSent={handleChat}
              heightClass="h-[560px]"
            />
          )}

          {activeTab === "ai" && <AskMatchPanel matchId={match.match_identifier} />}
        </div>

        {/* Sticky sidebar */}
        <aside className="space-y-6 lg:col-span-4">
          <PredictionPanel
            matchId={match.match_identifier}
            currentInnings={match.current_innings}
            currentOverNumber={match.current_over_number}
            legalBallsInOver={legalBallsInOver}
            totalOvers={match.total_overs}
            predictions={predictions}
            onSubmitted={(pred) => setPredictions((prev) => [pred, ...prev])}
            compact
          />
          {activeTab !== "ai" && (
            <AskMatchPanel matchId={match.match_identifier} compact />
          )}
          {activeTab !== "chat" && (
            <FanChatPanel
              matchId={match.match_identifier}
              messages={chatMessages}
              onMessageSent={handleChat}
              heightClass="h-[360px]"
            />
          )}
        </aside>
      </div>
    </div>
  );
}
