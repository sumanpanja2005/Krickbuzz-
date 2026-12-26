import { useEffect, useState } from "react";
import { LogOut, Mail, Play, Shield, Trophy, User } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { api, extractErrorMessage } from "../services/api";

export function ProfilePage() {
  const { user, isAdmin, logout } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [predictions, setPredictions] = useState([]);
  const [simulating, setSimulating] = useState(false);

  useEffect(() => {
    api
      .get("/api/matches/demo/predictions/me")
      .then((res) => setPredictions(res.data || []))
      .catch(() => {});
  }, []);

  const totalPoints = predictions.reduce((acc, p) => acc + (p.points || 0), 0);
  const exactHits = predictions.filter((p) => p.points === 10).length;

  const handleManualSimulate = async () => {
    setSimulating(true);
    try {
      const res = await api.post("/api/matches/demo/simulate");
      const evt = res.data?.event;
      showToast(`Simulated ball #${evt?.seq}: ${evt?.commentary}`, "success");
    } catch (err) {
      showToast(extractErrorMessage(err, "Failed to trigger simulation"), "error");
    } finally {
      setSimulating(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="kb-card p-6 sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-electric-500 to-emerald-600 font-display text-2xl font-extrabold text-navy-950 shadow-glow-sm">
              {user?.avatar || user?.name?.slice(0, 2).toUpperCase()}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="font-display text-2xl font-bold text-white">{user?.name}</h1>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold uppercase ${
                    isAdmin
                      ? "bg-amber-500/20 text-amber-300 border border-amber-500/40"
                      : "bg-electric-500/15 text-electric-400 border border-electric-500/30"
                  }`}
                >
                  {user?.role}
                </span>
              </div>
              <p className="mt-1 flex items-center gap-1.5 text-sm text-slate-400">
                <Mail className="h-3.5 w-3.5" />
                {user?.email}
              </p>
            </div>
          </div>

          <button
            onClick={() => {
              logout();
              navigate("/");
            }}
            className="kb-btn-secondary text-rose-300 hover:border-rose-500/50 hover:text-rose-200"
          >
            <LogOut className="h-4 w-4" />
            Log out
          </button>
        </div>

        <div className="mt-6 grid grid-cols-3 gap-3 border-t border-slate-800/80 pt-6">
          <div className="rounded-xl border border-slate-800 bg-navy-900/70 p-4 text-center">
            <Trophy className="mx-auto mb-1 h-4 w-4 text-amber-400" />
            <p className="tabular font-mono text-2xl font-bold text-white">{totalPoints}</p>
            <p className="text-xs text-slate-400">Total Points</p>
          </div>
          <div className="rounded-xl border border-slate-800 bg-navy-900/70 p-4 text-center">
            <User className="mx-auto mb-1 h-4 w-4 text-electric-400" />
            <p className="tabular font-mono text-2xl font-bold text-white">{exactHits}</p>
            <p className="text-xs text-slate-400">Exact Hits</p>
          </div>
          <div className="rounded-xl border border-slate-800 bg-navy-900/70 p-4 text-center">
            <Shield className="mx-auto mb-1 h-4 w-4 text-sky-400" />
            <p className="tabular font-mono text-2xl font-bold text-white">{predictions.length}</p>
            <p className="text-xs text-slate-400">Predictions</p>
          </div>
        </div>
      </div>

      {isAdmin && (
        <div className="kb-card border-amber-500/30 bg-amber-500/[0.04] p-6">
          <h2 className="flex items-center gap-2 font-display text-base font-bold text-amber-300">
            <Shield className="h-4 w-4" />
            Admin Simulation Controls
          </h2>
          <p className="mt-1 text-xs text-slate-400">
            Server-side admin role verified via JWT. Trigger an immediate delivery on the demo match.
          </p>
          <button
            onClick={handleManualSimulate}
            disabled={simulating}
            className="kb-btn-primary mt-4"
          >
            <Play className="h-4 w-4" />
            {simulating ? "Simulating..." : "Simulate Next Ball"}
          </button>
        </div>
      )}
    </div>
  );
}
