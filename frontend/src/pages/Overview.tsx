import { lazy, useMemo, useState, useTransition } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";
import { api, getAuthContext, type Incident, type ScorePoint } from "../api/client";
import { useCountUp } from "../hooks/useCountUp";
import { usePollingStatus } from "../hooks/usePollingStatus";
import { usePermissions } from "../hooks/usePermissions";
import { setSearchParam } from "../lib/searchParams";

const ScoreTrendChart = lazy(() => import("../components/charts/ScoreTrendChart"));

type FeedEvent = { at: number; line: string; kind: "RUN" | "INCIDENT" | "STATUS" };
type Range = "10" | "30d" | "all";

function useLiveQueryOptions() {
  return { refetchInterval: 15_000, refetchIntervalInBackground: false, staleTime: 5_000 } as const;
}

function eventsFrom(runs: Array<{ id: string; decision: string; score: string; created_at: string }>, incidents: Incident[]): FeedEvent[] {
  const events: FeedEvent[] = runs.map((run) => ({
    at: Date.parse(run.created_at),
    line: `QUALITY RUN ${run.id.slice(0, 8).toUpperCase()} ${run.decision} / SCORE ${Number(run.score).toFixed(0)}`,
    kind: "RUN",
  }));
  for (const incident of incidents) {
    events.push({ at: Date.parse(incident.created_at), line: `INCIDENT OPENED ${incident.title.toUpperCase()} / ${incident.severity}`, kind: "INCIDENT" });
    for (const event of incident.events) {
      if (event.to_status) events.push({
        at: Date.parse(event.created_at),
        line: `INCIDENT ${event.to_status.replaceAll("_", " ")} ${incident.title.toUpperCase()}`,
        kind: "STATUS",
      });
    }
  }
  return events.filter((event) => Number.isFinite(event.at)).sort((a, b) => b.at - a.at).slice(0, 14);
}

function SyncIndicator({ isFetching, updatedAt }: { isFetching: boolean; updatedAt: number }) {
  const text = usePollingStatus(isFetching, updatedAt);
  return <div className="sync-indicator" aria-live="polite">
    <svg viewBox="0 0 120 120" aria-hidden="true" className={isFetching ? "is-syncing" : ""}>
      <defs><path id="sync-circle-path" d="M60,60 m-43,0 a43,43 0 1,1 86,0 a43,43 0 1,1 -86,0" /></defs>
      <text><textPath href="#sync-circle-path">SYNCING / SYNCING / SYNCING / </textPath></text>
    </svg>
    <span>{text.startsWith("UPDATED") ? "●" : "↻"}</span>
    <small>{text}</small>
  </div>;
}

function GateUpload({ canRunGate }: { canRunGate: boolean }) {
  const queryClient = useQueryClient();
  const datasets = useQuery({ queryKey: ["datasets"], queryFn: api.datasets });
  const contracts = useQuery({ queryKey: ["contracts"], queryFn: api.contracts });
  const [open, setOpen] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [datasetId, setDatasetId] = useState("");
  const [name, setName] = useState("");
  const [contractName, setContractName] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file || !contractName) return;
    setError("");
    setSuccess("");
    try {
      const dataset = datasetId ? { id: datasetId } : await api.registerDataset(name.trim());
      const version = await api.uploadVersion(dataset.id, await file.text());
      const result = await api.runGate(version.id, contractName);
      setSuccess(`VERSION ${version.version} / ${result.decision} / SCORE ${Number(result.score).toFixed(0)}`);
      await queryClient.invalidateQueries();
      setFile(null);
      setName("");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "The quality gate request failed");
    }
  }

  if (!canRunGate) return null;
  return <section className="gate-cta" aria-labelledby="gate-cta-title">
    <div><p className="mono-label">NEXT ACTION / ADMIN OR ENGINEER</p><h2 id="gate-cta-title">SEND DATA<br />THROUGH THE GATE</h2></div>
    <button className="pill-button black gate-open" onClick={() => setOpen((value) => !value)} aria-expanded={open}>{open ? "CLOSE UPLOAD" : "UPLOAD + RUN GATE"}<span aria-hidden="true">↗</span></button>
    {open && <form className="upload-form" onSubmit={(event) => void submit(event)}>
      <label>DATASET<select value={datasetId} onChange={(event) => setDatasetId(event.target.value)}><option value="">CREATE A DATASET</option>{datasets.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
      {!datasetId && <label>NEW DATASET NAME<input value={name} onChange={(event) => setName(event.target.value)} required maxLength={200} /></label>}
      <label>CONTRACT<select value={contractName} onChange={(event) => setContractName(event.target.value)} required><option value="">SELECT CONTRACT</option>{contracts.data?.map((item) => <option key={`${item.name}-${item.version}`} value={item.name}>{item.name} / V{item.version}</option>)}</select></label>
      <label className="file-label">CSV FILE<input type="file" accept=".csv,text/csv" onChange={(event) => setFile(event.target.files?.[0] ?? null)} required /></label>
      <button className="pill-button orange" disabled={!file || !contractName}>{file ? `RUN ${file.name}` : "CHOOSE A CSV"}<span aria-hidden="true">↗</span></button>
      {error && <p className="form-error" role="alert">{error}</p>}
      {success && <p className="upload-success" role="status">{success}</p>}
    </form>}
  </section>;
}

export default function Overview() {
  const permissions = usePermissions(getAuthContext()?.role);
  const live = useLiveQueryOptions();
  const summary = useQuery({ queryKey: ["dashboard-summary"], queryFn: api.summary, ...live });
  const trend = useQuery({ queryKey: ["score-trend"], queryFn: () => api.scoreTrend(undefined, 200), ...live });
  const incidents = useQuery({ queryKey: ["incidents"], queryFn: api.incidents, ...live });
  const thresholds = useQuery({ queryKey: ["gate-config"], queryFn: api.gateConfig });
  const [search, setSearch] = useSearchParams();
  const [pending, startTransition] = useTransition();
  const range = (search.get("range") === "10" || search.get("range") === "30d" ? search.get("range") : "all") as Range;
  const updatedAt = Math.max(summary.dataUpdatedAt, trend.dataUpdatedAt, incidents.dataUpdatedAt);
  const currentStatus = usePollingStatus(summary.isFetching || trend.isFetching || incidents.isFetching, updatedAt);
  const points = trend.data ?? [];
  const visiblePoints = useMemo(() => {
    if (range === "10") return points.slice(-10);
    if (range === "30d") {
      const since = Date.now() - 30 * 24 * 60 * 60 * 1000;
      return points.filter((point) => Date.parse(point.created_at) >= since);
    }
    return points;
  }, [points, range]);
  const latestByDataset = new Map<string, ScorePoint>();
  for (const point of points) latestByDataset.set(point.dataset_id, point);
  const score = latestByDataset.size ? [...latestByDataset.values()].reduce((sum, point) => sum + point.score, 0) / latestByDataset.size : 0;
  const scoreCount = useCountUp(Math.round(score));
  const config = thresholds.data;
  const word = !latestByDataset.size ? "NO DATA" : score >= (config?.pass_minimum ?? 98) ? "PASS" : score >= (config?.block_below ?? 60) ? "WARN" : "BLOCK";
  const openIncidents = incidents.data?.filter((item) => item.status === "OPEN" || item.status === "ACKNOWLEDGED") ?? [];
  const severityCounts = ["CRITICAL", "HIGH", "MEDIUM", "LOW"].map((severity) => ({ severity, count: openIncidents.filter((item) => item.severity.toUpperCase() === severity).length }));
  const feed = eventsFrom(summary.data?.recent_runs ?? [], incidents.data ?? []);
  const incidentRunIds = new Set((incidents.data ?? []).map((item) => item.latest_quality_run_id));
  const chooseRange = (value: Range) => startTransition(() => setSearch((previous) => setSearchParam(previous, "range", value)));

  return <div className="overview-page">
    <section className="fleet-hero" aria-labelledby="fleet-title">
      <div className="hero-overline"><span className="mono-label">DATAGATE / WORKSPACE SIGNAL</span><button className="text-action" onClick={() => { void summary.refetch(); void trend.refetch(); void incidents.refetch(); }}>REFRESH SIGNAL</button></div>
      {summary.isError && <p className="error-band" role="alert">API UNAVAILABLE. START THE BACKEND AT LOCALHOST:8000 AND RETRY.</p>}
      <div className="fleet-number-row"><h1 id="fleet-title" aria-label={`Fleet score ${Math.round(score)} out of 100`}><span>{latestByDataset.size ? scoreCount : "—"}</span><small>/ 100</small></h1><div className={`fleet-word ${word.toLowerCase().replace(" ", "-")}`}>{word}</div></div>
      <div className="fleet-meta">
        <div><span className="mono-label">DATASETS</span><strong>{summary.data?.dataset_count ?? "—"}</strong></div>
        <SyncIndicator isFetching={summary.isFetching || trend.isFetching || incidents.isFetching} updatedAt={updatedAt} />
        <div className="severity-counts"><span className="mono-label">OPEN INCIDENTS / SEVERITY</span><strong>{openIncidents.length}</strong><span className="severity-inline">{severityCounts.filter((item) => item.count).map((item) => `${item.severity} ${item.count}`).join(" / ") || "NONE"}</span></div>
      </div>
      {!points.length && !summary.isLoading && !summary.isError && <p className="seed-instruction">NO QUALITY RUNS YET. START THE BACKEND, CREATE AN ADMIN, THEN SEED THE V1 / V2 / V3 DEMO FROM <Link to="/contracts">THE WORKSPACE</Link>.</p>}
    </section>

    <section className="marquee-zone" aria-label="Recent quality and incident events">
      <div className="marquee-tilt">
        {feed.length ? <>
          <div className="marquee-track orange-track"><div>{[...feed, ...feed].map((event, index) => <span key={`a-${event.at}-${index}`}>{event.line}<i> / </i></span>)}</div></div>
          <div className="marquee-track white-track"><div>{[...feed].reverse().concat([...feed].reverse()).map((event, index) => <span key={`b-${event.at}-${index}`}>{event.kind} / {event.line}<i> / </i></span>)}</div></div>
        </> : <div className="marquee-empty">{summary.isLoading || incidents.isLoading ? "SYNCING EVENT FEED" : "NO QUALITY OR INCIDENT EVENTS"}</div>}
      </div>
    </section>

    <section className="trend-section" aria-labelledby="trend-heading">
      <div className="section-heading on-black"><div><p className="mono-label">QUALITY RUNS / PERSISTED SCORE</p><h2 id="trend-heading">SCORE TRACE</h2></div><div className="range-switch" aria-label="Score trend range">{(["10", "30d", "all"] as const).map((value) => <button key={value} aria-pressed={range === value} onClick={() => chooseRange(value)}>{value === "10" ? "LAST 10" : value === "30d" ? "30 DAYS" : "ALL"}</button>)}</div></div>
      <div className="trend-chart on-black">
        {config && <ScoreTrendChart points={visiblePoints} passMinimum={config.pass_minimum} blockBelow={config.block_below} incidentRunIds={incidentRunIds} />}
        {(!config || trend.isLoading || pending) && <div className="chart-loading" role="status">{trend.isError || thresholds.isError ? "SCORE TRACE UNAVAILABLE" : "LOADING SCORE TRACE"}</div>}
      </div>
      <p className="chart-note mono-label">DASHBOARD STATUS: {currentStatus} / CIRCLED POINTS OPENED AN INCIDENT / THRESHOLDS FROM QUALITY CONFIG</p>
    </section>

    <section className="recent-events" aria-labelledby="recent-heading">
      <div className="section-heading"><div><p className="mono-label">OUTBOX / GATE ACTIVITY</p><h2 id="recent-heading">RECENT EVENTS</h2></div><Link className="text-action" to="/incidents">INCIDENT QUEUE ↗</Link></div>
      <div className="event-list">{feed.slice(0, 6).map((event, index) => <article className="event-row" key={`${event.at}-${event.kind}-${index}`}><span className="event-index">{String(index + 1).padStart(2, "0")}</span><strong>{event.line}</strong><time>{new Date(event.at).toLocaleString()}</time></article>)}
        {!feed.length && !summary.isLoading && <p className="empty-line">NO EVENTS. USE THE V1 / V2 / V3 DEMO TO CREATE QUALITY RUNS AND INCIDENT ACTIVITY.</p>}
      </div>
    </section>
    <GateUpload canRunGate={permissions.canRunGate} />
  </div>;
}
