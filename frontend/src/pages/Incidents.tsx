import { useDeferredValue, useMemo } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { api, getAuthContext } from "../api/client";
import { useIncidentTransition } from "../hooks/useIncidentTransition";
import { usePermissions } from "../hooks/usePermissions";
import { setSearchParam } from "../lib/searchParams";

const filters = ["ACTIVE", "ALL", "RESOLVED"] as const;
type Filter = typeof filters[number];

function IncidentList() {
  const client = useQueryClient();
  const options = { refetchInterval: 15_000, refetchIntervalInBackground: false } as const;
  const incidents = useQuery({ queryKey: ["incidents"], queryFn: api.incidents, ...options });
  const datasets = useQuery({ queryKey: ["datasets"], queryFn: api.datasets });
  const [params, setParams] = useSearchParams();
  const query = useDeferredValue(params.get("q") ?? "");
  const filter = filters.includes((params.get("status") ?? "ACTIVE") as Filter) ? (params.get("status") ?? "ACTIVE") as Filter : "ACTIVE";
  const datasetNames = useMemo(() => new Map((datasets.data ?? []).map((item) => [item.id, item.name])), [datasets.data]);
  const all = incidents.data ?? [];
  const activeCount = all.filter((item) => item.status === "OPEN" || item.status === "ACKNOWLEDGED").length;
  const shown = all.filter((item) => {
    const statusMatches = filter === "ALL" || (filter === "ACTIVE" ? item.status === "OPEN" || item.status === "ACKNOWLEDGED" : item.status === "RESOLVED" || item.status === "IGNORED");
    return statusMatches && `${item.title} ${item.check_name} ${datasetNames.get(item.dataset_id) ?? ""}`.toLowerCase().includes(query.toLowerCase());
  });
  const updateParam = (key: string, value: string) => setParams((previous) => setSearchParam(previous, key, value));

  return <div className="incidents-page">
    <section className="inventory-hero incident-hero"><div><p className="mono-label">QUALITY RESPONSE / OPEN {activeCount}</p><h1>INCIDENTS</h1></div><span className="mono-label">{all.length} TOTAL RECORDS</span></section>
    <section className="incident-controls"><label>FIND INCIDENTS<input type="search" value={params.get("q") ?? ""} onChange={(event) => updateParam("q", event.target.value)} placeholder="Title, check, or dataset" /></label><div className="range-switch on-orange" aria-label="Incident status filter">{filters.map((value) => <button key={value} aria-pressed={filter === value} onClick={() => updateParam("status", value)}>{value === "ACTIVE" ? `ACTIVE ${activeCount}` : value}</button>)}</div><button className="text-action" onClick={() => void client.invalidateQueries({ queryKey: ["incidents"] })}>REFRESH</button></section>
    {incidents.isError && <p className="error-band" role="alert">INCIDENT LIST COULD NOT LOAD. CHECK API HEALTH AND RETRY.</p>}
    {incidents.isLoading ? <div className="page-skeleton" role="status"><i /><i /></div> : <section className="incident-service-list on-black" aria-label="Incident records">
      <div className="incident-list-head"><span>INCIDENT / DATASET</span><span>SEVERITY</span><span>STATUS</span><span>OCCURRENCES</span><span>UPDATED</span></div>
      {shown.map((incident, index) => <Link to={`/incidents/${incident.id}`} className="incident-row" key={incident.id}>
        <span className="incident-index">{String(index + 1).padStart(2, "0")}</span><span className="incident-summary-text"><strong>{incident.title}</strong><small>{datasetNames.get(incident.dataset_id) ?? "UNKNOWN DATASET"} / {incident.check_name}</small></span>
        <span className={`incident-severity severity-${incident.severity.toLowerCase()}`}>{incident.severity}</span><span className={`incident-state state-${incident.status.toLowerCase()}`}>{incident.status.replaceAll("_", " ")}</span><span className="occurrence-count">{incident.occurrence_count}</span><time>{new Date(incident.updated_at).toLocaleString()}</time><span className="service-arrow" aria-hidden="true">↗</span>
      </Link>)}
      {!shown.length && <div className="empty-dark"><strong>{all.length ? "NO INCIDENTS MATCH THIS VIEW" : "NO INCIDENTS RECORDED"}</strong><span>{all.length ? "Change the status filter or search terms." : "Blocked quality runs appear after the worker processes the outbox."}</span></div>}
    </section>}
  </div>;
}

function Timeline({ incident }: { incident: NonNullable<ReturnType<typeof useIncidentQuery>['data']> }) {
  const events = [...incident.events].sort((a, b) => Date.parse(a.created_at) - Date.parse(b.created_at));
  return <section className="incident-timeline on-black" aria-labelledby="timeline-title"><div className="section-heading on-black"><div><p className="mono-label">AUDIT HISTORY / {events.length + 1} STATUS EVENTS</p><h2 id="timeline-title">INCIDENT TIMELINE</h2></div><strong className="timeline-occurrences">{incident.occurrence_count}<small> OCCURRENCES</small></strong></div>
    <ol><li><span className="timeline-mark" aria-hidden="true">O</span><div><strong>INCIDENT OPENED</strong><p>OUTBOX WORKER / {new Date(incident.created_at).toLocaleString()}</p><Link to={`/datasets/${incident.dataset_id}?run=${incident.first_quality_run_id}`}>FIRST QUALITY RUN ↗</Link></div></li>{events.map((event) => <li key={event.id}><span className={`timeline-mark state-${event.to_status?.toLowerCase() ?? "event"}`} aria-hidden="true">{event.to_status?.slice(0, 1) ?? "E"}</span><div><strong>{event.from_status ? `${event.from_status.replaceAll("_", " ")} → ${event.to_status?.replaceAll("_", " ")}` : event.event_type.replaceAll("_", " ")}</strong><p>{event.actor} / {new Date(event.created_at).toLocaleString()}</p>{event.reason && <blockquote>{event.reason}</blockquote>}</div></li>)}</ol>
  </section>;
}

function useIncidentQuery(incidentId: string) {
  return useQuery({ queryKey: ["incident", incidentId], queryFn: () => api.incident(incidentId), refetchInterval: 15_000, refetchIntervalInBackground: false });
}

function IncidentDetail({ incidentId }: { incidentId: string }) {
  const query = useIncidentQuery(incidentId);
  const incident = query.data;
  const dataset = useQuery({ queryKey: ["dataset", incident?.dataset_id], queryFn: () => api.dataset(incident?.dataset_id ?? ""), enabled: Boolean(incident?.dataset_id) });
  const latestRun = useQuery({ queryKey: ["quality-run", incident?.latest_quality_run_id], queryFn: () => api.run(incident?.latest_quality_run_id ?? ""), enabled: Boolean(incident?.latest_quality_run_id) });
  const firstRun = useQuery({ queryKey: ["quality-run", incident?.first_quality_run_id], queryFn: () => api.run(incident?.first_quality_run_id ?? ""), enabled: Boolean(incident?.first_quality_run_id) });
  const transition = useIncidentTransition(incidentId);
  const permissions = usePermissions(getAuthContext()?.role);

  if (query.isLoading) return <div className="page-skeleton" role="status"><i /><i /></div>;
  if (query.isError || !incident) return <section className="error-section"><p className="mono-label">INCIDENT LOOKUP FAILED</p><h1>INCIDENT UNAVAILABLE</h1><Link to="/incidents">RETURN TO INCIDENTS ↗</Link></section>;
  const isOpen = incident.status === "OPEN" || incident.status === "ACKNOWLEDGED";
  const statusName = incident.status.replaceAll("_", " ");
  const submitTransition = (to_status: "ACKNOWLEDGED" | "RESOLVED" | "IGNORED") => transition.mutate({ to_status });

  return <div className="incident-detail-page">
    <Link className="back-action mono-label" to="/incidents">← INCIDENTS</Link>
    <section className="incident-detail-hero"><div><p className="mono-label">INCIDENT / {incident.id.slice(0, 8).toUpperCase()} / {incident.severity}</p><h1>{incident.title}</h1><p>{dataset.data?.name ?? "DATASET"} / {incident.check_name}</p></div><div className="incident-status-hero"><span className={`incident-state state-${incident.status.toLowerCase()}`}>{statusName}</span><strong>{incident.occurrence_count}<small> OCCURRENCES</small></strong></div></section>
    <p className="incident-description">{incident.description}</p>
    {transition.isError && <p className="error-band" role="alert">STATUS CHANGE FAILED. THE SAVED INCIDENT STATE HAS BEEN RESTORED. {transition.error.message}</p>}
    <p className="visually-hidden" aria-live="polite">{transition.isPending ? `Incident status changing to ${transition.variables?.to_status}.` : transition.isSuccess ? `Incident status is now ${transition.data.status}.` : ""}</p>
    <div className="linked-runs on-black"><p className="mono-label">LINKED QUALITY RUNS</p><div>{[
      { label: "FIRST RUN", run: firstRun.data }, { label: "LATEST RUN", run: latestRun.data },
    ].map(({ label, run }) => <span key={label}><small>{label}</small>{run ? <><Link to={`/datasets/${incident.dataset_id}?run=${run.id}`}>{run.id.slice(0, 8).toUpperCase()} ↗</Link><b>{run.decision} / {Number(run.score).toFixed(0)}</b></> : <i>LOADING RUN</i>}</span>)}</div></div>
    <Timeline incident={incident} />
    {permissions.canTransitionIncidents && isOpen ? <section className="transition-actions" aria-label="Incident transitions"><p className="mono-label">NEXT VALID ACTION</p><div>{incident.status === "OPEN" && <button className="pill-button black" disabled={transition.isPending} onClick={() => submitTransition("ACKNOWLEDGED")}>ACKNOWLEDGE</button>}<button className="pill-button black" disabled={transition.isPending} onClick={() => submitTransition("RESOLVED")}>RESOLVE</button><button className="pill-button outline" disabled={transition.isPending} onClick={() => submitTransition("IGNORED")}>IGNORE</button></div></section> : <p className="mono-label closed-status">{isOpen ? "YOUR ROLE IS READ ONLY" : `INCIDENT ${statusName} / HISTORY PRESERVED`}</p>}
  </div>;
}

export default function Incidents() {
  const { incidentId } = useParams();
  return incidentId ? <IncidentDetail incidentId={incidentId} /> : <IncidentList />;
}
