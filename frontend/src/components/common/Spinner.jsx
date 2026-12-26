import { Loader2 } from "lucide-react";

export function Spinner({ label = "Loading...", className = "" }) {
  return (
    <div className={`flex flex-col items-center justify-center gap-3 py-12 text-slate-400 ${className}`}>
      <Loader2 className="h-7 w-7 animate-spin text-electric-500" />
      <p className="text-sm font-medium">{label}</p>
    </div>
  );
}
