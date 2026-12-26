import { RefreshCw, Wifi, WifiOff } from "lucide-react";

export function ConnectionBadge({ status = "connecting", lastSeq = 0, onReconnect }) {
  const configs = {
    live: {
      dot: "bg-electric-500 animate-pulse",
      text: "text-electric-400",
      border: "border-electric-500/30 bg-electric-500/10",
      label: "LIVE SYNC",
      Icon: Wifi,
    },
    connecting: {
      dot: "bg-sky-400 animate-pulse",
      text: "text-sky-300",
      border: "border-sky-500/30 bg-sky-500/10",
      label: "CONNECTING",
      Icon: Wifi,
    },
    reconnecting: {
      dot: "bg-amber-400 animate-ping",
      text: "text-amber-300",
      border: "border-amber-500/30 bg-amber-500/10",
      label: "RECONNECTING",
      Icon: WifiOff,
    },
    offline: {
      dot: "bg-rose-500",
      text: "text-rose-300",
      border: "border-rose-500/30 bg-rose-500/10",
      label: "OFFLINE",
      Icon: WifiOff,
    },
  };
  const cfg = configs[status] || configs.connecting;

  return (
    <div
      className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-semibold tracking-wide ${cfg.border} ${cfg.text}`}
      role="status"
      aria-live="polite"
    >
      <span className={`h-2 w-2 rounded-full ${cfg.dot}`} />
      <span>{cfg.label}</span>
      <span className="tabular font-mono text-[11px] text-slate-400">#{lastSeq}</span>
      {status !== "live" && onReconnect && (
        <button
          onClick={onReconnect}
          aria-label="Reconnect live feed"
          className="ml-1 rounded-full p-0.5 text-slate-300 transition hover:bg-white/10 hover:text-white"
        >
          <RefreshCw className="h-3 w-3" />
        </button>
      )}
    </div>
  );
}
