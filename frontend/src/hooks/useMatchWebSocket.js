import { useCallback, useEffect, useRef, useState } from "react";
import { api, getWsUrl } from "../services/api";

/**
 * Native WebSocket hook with:
 * - Strict sequence deduplication (`lastSeq`)
 * - Sequence gap detection + REST catch-up (`/api/matches/:id/balls?since=`)
 * - Exponential backoff automatic reconnection
 * - Heartbeat ping/pong
 * - Callback fan-out for `ball`, `commentary_update`, `chat`, `leaderboard_update`, `match_state`
 */
export function useMatchWebSocket({
  matchId = "demo",
  initialSeq = 0,
  enabled = true,
  onBall,
  onCommentaryUpdate,
  onChat,
  onLeaderboardUpdate,
  onMatchState,
}) {
  const [status, setStatus] = useState("connecting"); // connecting | live | reconnecting | offline
  const [lastSeq, setLastSeq] = useState(initialSeq);
  const [reconnectAttempt, setReconnectAttempt] = useState(0);

  const lastSeqRef = useRef(initialSeq);
  const wsRef = useRef(null);
  const reconnectTimerRef = useRef(null);
  const pingTimerRef = useRef(null);
  const gapFetchingRef = useRef(false);
  const unmountedRef = useRef(false);

  const callbacksRef = useRef({
    onBall,
    onCommentaryUpdate,
    onChat,
    onLeaderboardUpdate,
    onMatchState,
  });
  callbacksRef.current = {
    onBall,
    onCommentaryUpdate,
    onChat,
    onLeaderboardUpdate,
    onMatchState,
  };

  useEffect(() => {
    if (initialSeq > lastSeqRef.current) {
      lastSeqRef.current = initialSeq;
      setLastSeq(initialSeq);
    }
  }, [initialSeq]);

  const fetchGap = useCallback(
    async (fromSeq) => {
      if (gapFetchingRef.current) return;
      gapFetchingRef.current = true;
      try {
        const res = await api.get(`/api/matches/${encodeURIComponent(matchId)}/balls`, {
          params: { since: fromSeq },
        });
        const missed = res.data?.balls || [];
        for (const ball of missed) {
          if (typeof ball.seq === "number" && ball.seq > lastSeqRef.current) {
            lastSeqRef.current = ball.seq;
            setLastSeq(ball.seq);
            callbacksRef.current.onBall?.(ball);
          }
        }
      } catch {
        // Silent retry on next delivery or reconnect
      } finally {
        gapFetchingRef.current = false;
      }
    },
    [matchId]
  );

  const handleMessage = useCallback(
    (raw) => {
      let data;
      try {
        data = JSON.parse(raw);
      } catch {
        return;
      }

      if (data.type === "pong") return;

      if (data.type === "ball" && typeof data.seq === "number") {
        // Ignore duplicate or already processed sequences
        if (data.seq <= lastSeqRef.current) return;

        // Detect sequence gap -> backfill from PostgreSQL via REST
        if (lastSeqRef.current > 0 && data.seq > lastSeqRef.current + 1) {
          fetchGap(lastSeqRef.current);
        }

        lastSeqRef.current = data.seq;
        setLastSeq(data.seq);
        callbacksRef.current.onBall?.(data);
        return;
      }

      if (data.type === "commentary_update") {
        callbacksRef.current.onCommentaryUpdate?.(data);
        return;
      }

      if (data.type === "chat") {
        callbacksRef.current.onChat?.(data.message || data);
        return;
      }

      if (data.type === "leaderboard_update") {
        callbacksRef.current.onLeaderboardUpdate?.(data);
        return;
      }

      if (data.type === "match_state") {
        callbacksRef.current.onMatchState?.(data);
      }
    },
    [fetchGap]
  );

  const connect = useCallback(() => {
    if (!enabled || unmountedRef.current) return;
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) return;

    const url = getWsUrl(matchId, lastSeqRef.current);
    setStatus((prev) => (prev === "offline" || prev === "reconnecting" ? "reconnecting" : "connecting"));

    const socket = new WebSocket(url);
    wsRef.current = socket;

    socket.onopen = () => {
      if (unmountedRef.current) {
        socket.close();
        return;
      }
      setStatus("live");
      setReconnectAttempt(0);

      if (pingTimerRef.current) clearInterval(pingTimerRef.current);
      pingTimerRef.current = setInterval(() => {
        if (socket.readyState === WebSocket.OPEN) {
          socket.send("ping");
        }
      }, 25000);
    };

    socket.onmessage = (event) => {
      handleMessage(event.data);
    };

    socket.onerror = () => {
      // onclose triggers reconnect
    };

    socket.onclose = () => {
      if (pingTimerRef.current) {
        clearInterval(pingTimerRef.current);
        pingTimerRef.current = null;
      }
      if (unmountedRef.current || !enabled) return;

      setStatus("reconnecting");
      setReconnectAttempt((prev) => {
        const next = prev + 1;
        const delayMs = Math.min(15000, 1000 * Math.pow(2, Math.min(next - 1, 4)));
        if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current);
        reconnectTimerRef.current = setTimeout(() => {
          connect();
        }, delayMs);
        return next;
      });
    };
  }, [enabled, matchId, handleMessage]);

  useEffect(() => {
    unmountedRef.current = false;
    if (enabled) {
      connect();
    }
    return () => {
      unmountedRef.current = true;
      if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current);
      if (pingTimerRef.current) clearInterval(pingTimerRef.current);
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [connect, enabled, matchId]);

  const reconnectNow = useCallback(() => {
    if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current);
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    setReconnectAttempt(0);
    connect();
  }, [connect]);

  return { status, lastSeq, reconnectAttempt, reconnectNow };
}
