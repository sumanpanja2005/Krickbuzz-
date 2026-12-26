import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export function RunsPerOverChart({ recentOvers = [] }) {
  const data = [...recentOvers].reverse().map((ov) => ({
    name: `Ov ${ov.over}`,
    runs: ov.runs,
    wickets: ov.wickets,
    bowler: ov.bowler,
  }));

  return (
    <div className="kb-card p-4">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="font-display text-sm font-bold uppercase tracking-wider text-white">
          Runs Per Over
        </h2>
        <div className="flex items-center gap-3 text-[11px] text-slate-400">
          <span className="flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-sm bg-electric-500" /> Runs
          </span>
          <span className="flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-sm bg-rose-500" /> Wicket Over
          </span>
        </div>
      </div>

      {data.length === 0 ? (
        <div className="flex h-44 items-center justify-center text-xs text-slate-500">
          Chart populates as overs progress.
        </div>
      ) : (
        <div className="h-44 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} margin={{ top: 6, right: 6, left: -24, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
              <XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 11 }} axisLine={false} tickLine={false} />
              <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} axisLine={false} tickLine={false} allowDecimals={false} />
              <Tooltip
                cursor={{ fill: "rgba(255,255,255,0.04)" }}
                contentStyle={{
                  backgroundColor: "#0A101D",
                  border: "1px solid #334155",
                  borderRadius: "0.75rem",
                  color: "#f8fafc",
                  fontSize: "12px",
                }}
                formatter={(value, _name, item) => [
                  `${value} runs${item.payload.wickets ? ` (${item.payload.wickets}W)` : ""}`,
                  item.payload.bowler || "Over",
                ]}
              />
              <Bar dataKey="runs" radius={[6, 6, 0, 0]} maxBarSize={38}>
                {data.map((entry, idx) => (
                  <Cell
                    key={`cell-${idx}`}
                    fill={entry.wickets > 0 ? "#F43F5E" : entry.runs >= 11 ? "#A855F7" : "#00E676"}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
