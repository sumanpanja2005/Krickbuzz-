export function getTeamInitials(name = "") {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "KB";
  if (parts.length === 1) return parts[0].slice(0, 3).toUpperCase();
  return (parts[0][0] + parts[1][0]).toUpperCase();
}

const TEAM_COLORS = {
  "Mumbai Strikers": "from-blue-600 to-cyan-500",
  "Bengaluru Challengers": "from-rose-600 to-amber-500",
  "Chennai Kings": "from-amber-400 to-yellow-600",
  "Delhi Capitals": "from-indigo-600 to-sky-500",
};

export function getTeamGradient(name = "") {
  return TEAM_COLORS[name] || "from-emerald-600 to-teal-500";
}

export function formatTimeShort(ts) {
  if (!ts) return "";
  try {
    const d = new Date(ts);
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  } catch {
    return "";
  }
}

export function formatTimeClock(ts) {
  if (!ts) return "";
  try {
    const d = new Date(ts);
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  } catch {
    return "";
  }
}

export function formatBallBadge(ball) {
  if (!ball) return { label: "·", cls: "bg-slate-800 text-slate-300 border-slate-700" };
  if (ball.wicket) {
    return {
      label: "W",
      cls: "bg-rose-500/20 text-rose-400 border-rose-500/50 ring-1 ring-rose-500/30",
    };
  }
  const extraType = ball.extraType || ball.extra_type;
  if (extraType === "wide") {
    return {
      label: `${ball.extras ?? ball.runs ?? 1}wd`,
      cls: "bg-amber-500/15 text-amber-300 border-amber-500/40",
    };
  }
  if (extraType === "noball") {
    return {
      label: `${ball.runs ?? 1}nb`,
      cls: "bg-orange-500/15 text-orange-300 border-orange-500/40",
    };
  }
  if (extraType === "bye") {
    return {
      label: `${ball.extras ?? ball.runs ?? 1}b`,
      cls: "bg-slate-700/80 text-slate-200 border-slate-600",
    };
  }
  if (extraType === "legbye") {
    return {
      label: `${ball.extras ?? ball.runs ?? 1}lb`,
      cls: "bg-slate-700/80 text-slate-200 border-slate-600",
    };
  }
  const r = ball.batterRuns ?? ball.batter_runs ?? ball.runs ?? 0;
  if (r === 6) {
    return {
      label: "6",
      cls: "bg-purple-500/25 text-purple-300 border-purple-400/50 font-bold",
    };
  }
  if (r === 4) {
    return {
      label: "4",
      cls: "bg-sky-500/20 text-sky-300 border-sky-400/50 font-bold",
    };
  }
  if (r === 0) {
    return {
      label: "•",
      cls: "bg-navy-900 text-slate-500 border-slate-800",
    };
  }
  return {
    label: String(r),
    cls: "bg-electric-500/10 text-electric-400 border-electric-500/30",
  };
}

export function formatTokenBadge(token = "") {
  const t = String(token);
  if (t === "W") return "bg-rose-500/20 text-rose-400 border-rose-500/50";
  if (t === "6") return "bg-purple-500/25 text-purple-300 border-purple-400/50";
  if (t === "4") return "bg-sky-500/20 text-sky-300 border-sky-400/50";
  if (t.includes("wd") || t.includes("nb")) return "bg-amber-500/15 text-amber-300 border-amber-500/40";
  if (t === "0") return "bg-navy-900 text-slate-500 border-slate-800";
  return "bg-electric-500/10 text-electric-400 border-electric-500/30";
}

export function formatOversFromBalls(legalBalls = 0) {
  return `${Math.floor(legalBalls / 6)}.${legalBalls % 6}`;
}
