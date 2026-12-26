import { useCallback, useEffect, useState } from "react";
import { MessageSquare } from "lucide-react";
import { api } from "../services/api";
import { useMatchWebSocket } from "../hooks/useMatchWebSocket";
import { Spinner } from "../components/common/Spinner";
import { ConnectionBadge } from "../components/common/ConnectionBadge";
import { FanChatPanel } from "../components/chat/FanChatPanel";

export function FanZonePage() {
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(true);

  const loadChat = useCallback(async () => {
    try {
      const res = await api.get("/api/matches/demo/chat");
      setMessages(res.data?.messages || []);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadChat();
  }, [loadChat]);

  const handleIncoming = useCallback((msg) => {
    setMessages((prev) => {
      if (prev.some((m) => m.id === msg.id)) return prev;
      return [...prev, msg].slice(-150);
    });
  }, []);

  const { status, lastSeq, reconnectNow } = useMatchWebSocket({
    matchId: "demo",
    enabled: true,
    onChat: handleIncoming,
  });

  if (loading) {
    return <Spinner label="Opening Fan Zone..." className="min-h-[50vh]" />;
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 font-display text-2xl font-bold text-white">
            <MessageSquare className="h-6 w-6 text-electric-400" />
            Fan Zone Live Chat
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Real-time match discussion • AI moderated • 5 messages / 10 seconds limit.
          </p>
        </div>
        <ConnectionBadge status={status} lastSeq={lastSeq} onReconnect={reconnectNow} />
      </div>

      <FanChatPanel
        matchId="demo"
        messages={messages}
        onMessageSent={handleIncoming}
        heightClass="h-[600px]"
      />
    </div>
  );
}
