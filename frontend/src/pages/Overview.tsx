import { useEffect, useState } from "react";
import { ArrowDownRight, ArrowUpRight, CircleAlert, Database, Gauge, RefreshCw } from "lucide-react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, type DashboardSummary, type ScorePoint } from "../api/client";

function useDashboard() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [trend, setTrend] = useState<ScorePoint[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const refresh = () => {
    setLoading(true);
    setError("");
    Promise.all([api.summary(), api.scoreTrend()])
      .then(([nextSummary, nextTrend]) => { setSummary(nextSummary); setTrend(nextTrend); })
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "Could not load dashboard"))
      .finally(() => setLoading(false));
  };
  useEffect(refresh, []);
  return { summary, trend, error, loading, refresh };
}

const decisionClass = (decision: string) => decision.toLowerCase();

export default function Overview() {
  const { summary, trend, error, loading, refresh } = useDashboard();
  const cards = summary ? [
    { label: "Datasets", value: summary.dataset_count, icon: Database, tone: "green" },
    { label: "Quality runs", value: summary.quality_run_count, icon: Gauge, tone: "blue" },
    { label: "Open incidents", value: summary.open_incident_count, icon: CircleAlert, tone: "red" },
    { label: "Blocked runs", value: summary.blocked_run_count, icon: summary.blocked_run_count ? ArrowDownRight : ArrowUpRight, tone: "amber" },
  ] : [];

  return <>
    <div className="page-heading text-left">
      <div><div className="eyebrow">QUALITY OPERATIONS</div><h1>Overview</h1><p>Monitor dataset health and quality gate activity.</p></div>
      <button className="icon-button" onClick={refresh} aria-label="Refresh dashboard" title="Refresh"><RefreshCw size={16} /></button>
    </div>
    {error && <div className="notice error">API unavailable: {error}. Start the backend at localhost:8000.</div>}
    <section className="metric-grid" aria-label="Platform counts">
      {(loading ? ["Datasets", "Quality runs", "Open incidents", "Blocked runs"] : cards.map((card) => card.label)).map((label) => {
        const card = cards.find((item) => item.label === label);
        const Icon = card?.icon ?? Gauge;
        return <div className="metric" key={label}><div className={`metric-icon ${card?.tone ?? "muted"}`}><Icon size={17} /></div><div><div className="metric-value">{loading ? "--" : card?.value}</div><div className="metric-label">{label}</div></div></div>;
      })}
    </section>
    <section className="overview-grid">
      <div className="panel trend-panel">
        <div className="panel-heading"><div><h2>Score trend</h2><p>Latest persisted gate scores across datasets</p></div><span className="unit-label">SCORE / 100</span></div>
        {trend.length ? <div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><LineChart data={trend} margin={{ top: 12, right: 10, left: -18, bottom: 2 }}>
          <CartesianGrid stroke="#e8eeeb" vertical={false} />
          <XAxis dataKey="version" tickFormatter={(value, index) => `${trend[index]?.dataset_name.slice(0, 10)} v${value}`} tick={{ fill: "#87948f", fontSize: 10 }} axisLine={false} tickLine={false} />
          <YAxis domain={[0, 100]} tick={{ fill: "#87948f", fontSize: 10 }} axisLine={false} tickLine={false} />
          <Tooltip labelFormatter={(_, payload) => payload[0]?.payload.dataset_name + ` v${payload[0]?.payload.version}`} formatter={(value) => [`${value}/100`, "Score"]} />
          <Line type="monotone" dataKey="score" stroke="#118463" strokeWidth={2.5} dot={{ r: 3, fill: "#118463", strokeWidth: 0 }} activeDot={{ r: 5 }} />
        </LineChart></ResponsiveContainer></div> : <div className="chart-empty">{loading ? "Loading scores…" : "No quality runs recorded yet"}</div>}
      </div>
      <div className="panel recent-panel">
        <div className="panel-heading"><div><h2>Recent runs</h2><p>Latest quality gate results</p></div></div>
        <div className="run-list">
          {summary?.recent_runs.map((run) => <div className="run-row" key={run.id}>
            <span className={`decision-mark ${decisionClass(run.decision)}`} />
            <div className="run-main"><strong>{run.decision === "BLOCK" ? "Gate blocked" : run.decision === "WARN" ? "Warnings found" : "Gate passed"}</strong><small>{new Date(run.created_at).toLocaleString()} · {run.check_results.length} checks</small></div>
            <div className="run-score">{Number(run.score).toFixed(0)}<small>/100</small></div>
            <span className={`decision-badge ${decisionClass(run.decision)}`}>{run.decision}</span>
          </div>)}
          {!loading && !error && !summary?.recent_runs.length && <div className="list-empty">No runs yet. Seed the demo to see the gate in action.</div>}
        </div>
      </div>
    </section>
  </>;
}
