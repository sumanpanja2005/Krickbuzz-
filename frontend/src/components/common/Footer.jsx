import { Link } from "react-router-dom";
import { Zap } from "lucide-react";

export function Footer() {
  return (
    <footer className="mt-auto border-t border-slate-800/70 bg-navy-950/90 py-8">
      <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-4 text-sm text-slate-500 sm:flex-row sm:px-6 lg:px-8">
        <div className="flex items-center gap-2">
          <Zap className="h-4 w-4 text-electric-500" />
          <span className="font-display font-semibold text-slate-300">Krikbuzz Live</span>
          <span>• Real-Time Cricket Match Centre with AI</span>
        </div>
        <div className="flex flex-wrap items-center gap-4">
          <Link to="/match/demo" className="transition hover:text-electric-400">
            Live Match
          </Link>
          <Link to="/predictions" className="transition hover:text-electric-400">
            Predictions
          </Link>
          <Link to="/leaderboard" className="transition hover:text-electric-400">
            Leaderboard
          </Link>
          <Link to="/fanzone" className="transition hover:text-electric-400">
            Fan Zone
          </Link>
          <Link to="/ask" className="transition hover:text-electric-400">
            Ask AI
          </Link>
        </div>
      </div>
    </footer>
  );
}
