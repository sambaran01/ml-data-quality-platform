import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, ArrowLeft, Check, ChevronRight, CircleCheck, Clock3, RotateCw } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type Dataset, type Incident, type QualityRun } from "../api/client";

type Filter = "ACTIVE" | "ALL" | "RESOLVED";

function IncidentList() {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [filter, setFilter] = useState<Filter>("ACTIVE");
  const [error, setError] = useState("");
  const load = () => Promise.all([api.incidents(), api.datasets()]).then(([items, datasetItems]) => {
    setIncidents(items); setDatasets(datasetItems);
  }).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "Could not load incidents"));
  useEffect(() => { void load(); }, []);
  const datasetNames = useMemo(() => new Map(datasets.map((dataset) => [dataset.id, dataset.name])), [datasets]);
  const shown = incidents.filter((incident) => filter === "ALL" || (filter === "ACTIVE" ? ["OPEN", "ACKNOWLEDGED"].includes(incident.status) : ["RESOLVED", "IGNORED"].includes(incident.status)));
  const activeCount = incidents.filter((item) => ["OPEN", "ACKNOWLEDGED"].includes(item.status)).length;

  return <>
    <div className="page-heading"><div><div className="eyebrow">QUALITY RESPONSE</div><h1>Incidents</h1><p>Investigate and resolve quality failures across datasets.</p></div><button className="icon-button" onClick={() => void load()} aria-label="Refresh incidents" title="Refresh"><RotateCw size={16} /></button></div>
    <div className="incident-toolbar"><div className="segmented" role="tablist" aria-label="Incident status filter">{(["ACTIVE", "ALL", "RESOLVED"] as Filter[]).map((value) => <button key={value} role="tab" aria-selected={filter === value} className={filter === value ? "selected" : ""} onClick={() => setFilter(value)}>{value === "ACTIVE" ? `Active · ${activeCount}` : value === "RESOLVED" ? "Closed" : "All"}</button>)}</div><span className="inventory-total"><AlertTriangle size={14} />{shown.length} shown</span></div>
    {error && <div className="notice error">Could not load incidents: {error}</div>}
    <div className="panel table-panel"><div className="table-head incident-columns"><span>INCIDENT</span><span>DATASET</span><span>SEVERITY</span><span>STATUS</span><span>OCCURRENCES</span><span /></div>
      {shown.map((incident) => <Link to={`/incidents/${incident.id}`} className="table-row incident-columns incident-link" key={incident.id}>
        <span className="incident-title"><span className={`severity-mark ${incident.severity.toLowerCase()}`} /><span><strong>{incident.title}</strong><small>{incident.check_name} · updated {new Date(incident.updated_at).toLocaleString()}</small></span></span>
        <span className="table-value">{datasetNames.get(incident.dataset_id) ?? "Dataset"}</span>
        <span className={`severity-label ${incident.severity.toLowerCase()}`}>{incident.severity}</span>
        <span className={`status-label ${incident.status.toLowerCase()}`}>{incident.status.replace("_", " ")}</span>
        <span className="table-value">{incident.occurrence_count}</span><ChevronRight size={15} className="row-chevron" />
      </Link>)}
      {!shown.length && !error && <div className="blank-slate"><CircleCheck size={22} /><strong>{filter === "ACTIVE" ? "No active incidents" : "No incidents in this view"}</strong><span>New failures appear here after the worker processes them.</span></div>}
    </div>
  </>;
}

function IncidentDetail({ incidentId }: { incidentId: string }) {
  const navigate = useNavigate();
  const [incident, setIncident] = useState<Incident | null>(null);
  const [dataset, setDataset] = useState<Dataset | null>(null);
  const [run, setRun] = useState<QualityRun | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const load = () => api.incident(incidentId).then((item) => {
    setIncident(item);
    return Promise.all([api.dataset(item.dataset_id), api.run(item.latest_quality_run_id)]);
  }).then(([datasetItem, runItem]) => { setDataset(datasetItem); setRun(runItem); })
    .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "Could not load incident"));
  useEffect(() => { void load(); }, [incidentId]);
  const transition = async (status: "ACKNOWLEDGED" | "RESOLVED") => {
    setBusy(true); setError("");
    try { setIncident(await api.transitionIncident(incidentId, status)); await load(); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Could not update incident"); }
    finally { setBusy(false); }
  };

  if (error && !incident) return <><button className="back-link" onClick={() => navigate("/incidents")}><ArrowLeft size={15} /> Incidents</button><div className="notice error">{error}</div></>;
  if (!incident) return <div className="chart-empty">Loading incident…</div>;
  const canAcknowledge = incident.status === "OPEN";
  const canResolve = ["OPEN", "ACKNOWLEDGED"].includes(incident.status);
  return <>
    <button className="back-link" onClick={() => navigate("/incidents")}><ArrowLeft size={15} /> Incidents</button>
    <div className="page-heading incident-detail-heading"><div><div className="eyebrow">INCIDENT DETAIL · {incident.id.slice(0, 8).toUpperCase()}</div><h1>{incident.title}</h1><p>{dataset?.name ?? "Dataset"} · {incident.check_name}</p></div><span className={`status-label prominent ${incident.status.toLowerCase()}`}>{incident.status.replace("_", " ")}</span></div>
    {error && <div className="notice error">{error}</div>}
    <section className="panel incident-summary"><div className="summary-cell"><span>SEVERITY</span><strong className={`severity-label ${incident.severity.toLowerCase()}`}>{incident.severity}</strong></div><div className="summary-cell"><span>OCCURRENCES</span><strong>{incident.occurrence_count}</strong></div><div className="summary-cell"><span>FIRST SEEN</span><strong>{new Date(incident.created_at).toLocaleString()}</strong></div><div className="summary-cell"><span>LAST UPDATED</span><strong>{new Date(incident.updated_at).toLocaleString()}</strong></div></section>
    <div className="incident-detail-grid">
      <section className="panel"><div className="panel-heading"><div><h2>Failure details</h2><p>Latest associated gate evidence</p></div></div><div className="incident-description"><p>{incident.description}</p>{run && <><div className="run-reference"><span>QUALITY RUN</span><Link to={`/datasets/${incident.dataset_id}`}>{run.id}</Link><span className={`decision-badge ${run.decision.toLowerCase()}`}>{run.decision} · {Number(run.score).toFixed(0)}</span></div><div className="failure-checks">{run.check_results.filter((check) => check.status === "FAIL").map((check) => <div className="failure-check" key={check.id}><AlertTriangle size={14} /><div><strong>{check.check_name}</strong><small>{check.message}</small></div></div>)}</div></>}</div></section>
      <section className="panel"><div className="panel-heading"><div><h2>Activity</h2><p>Audited lifecycle history</p></div></div><div className="timeline"><div className="timeline-item"><span className="timeline-dot open" /><div><strong>Incident opened</strong><small>{new Date(incident.created_at).toLocaleString()}</small></div></div>{incident.events.map((event) => <div className="timeline-item" key={event.id}><span className={`timeline-dot ${event.to_status?.toLowerCase() ?? ""}`} /><div><strong>{event.to_status?.replace("_", " ") ?? event.event_type}</strong><small>{event.actor} · {new Date(event.created_at).toLocaleString()}{event.reason ? ` · ${event.reason}` : ""}</small></div></div>)}</div></section>
    </div>
    {canResolve || canAcknowledge ? <div className="incident-actions">{canAcknowledge && <button className="button secondary" disabled={busy} onClick={() => void transition("ACKNOWLEDGED")}><Check size={15} /> Acknowledge</button>}{canResolve && <button className="button primary" disabled={busy} onClick={() => void transition("RESOLVED")}><CircleCheck size={15} /> Resolve incident</button>}</div> : <div className="closed-note"><Clock3 size={14} /> This incident is closed. Its lifecycle history is preserved.</div>}
  </>;
}

export default function Incidents() {
  const { incidentId } = useParams();
  return incidentId ? <IncidentDetail incidentId={incidentId} /> : <IncidentList />;
}
