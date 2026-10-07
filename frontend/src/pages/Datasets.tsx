import { lazy, useDeferredValue, useMemo, useTransition } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { api, type Dataset, type DriftResult, type QualityRun } from "../api/client";
import { StatusTag } from "../components/StatusTag";
import CheckMatrix from "../components/CheckMatrix";
import { setSearchParam } from "../lib/searchParams";

const ScoreTrendChart = lazy(() => import("../components/charts/ScoreTrendChart"));
const DistributionChart = lazy(() => import("../components/charts/DistributionChart"));

const decisions = ["ALL", "PASS", "WARN", "BLOCK"] as const;
type DecisionFilter = typeof decisions[number];

function asNumber(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function ScoreSegments({ score }: { score: number }) {
  const filled = Math.round(Math.max(0, Math.min(100, score)) / 10);
  return <span className="score-segments" role="img" aria-label={`Score ${Math.round(score)} out of 100`}>
    {Array.from({ length: 10 }, (_, index) => <i key={index} className={index < filled ? "filled" : ""} />)}
  </span>;
}

function DatasetList() {
  const datasets = useQuery({ queryKey: ["datasets"], queryFn: api.datasets });
  const runs = useQuery({ queryKey: ["quality-runs"], queryFn: () => api.runs(500) });
  const contracts = useQuery({ queryKey: ["contracts"], queryFn: api.contracts });
  const [params, setParams] = useSearchParams();
  const [pending, startTransition] = useTransition();
  const query = useDeferredValue(params.get("q") ?? "");
  const filter = decisions.includes((params.get("decision") ?? "ALL") as DecisionFilter) ? (params.get("decision") ?? "ALL") as DecisionFilter : "ALL";
  const contractMap = useMemo(() => new Map((contracts.data ?? []).map((item) => [item.id, item])), [contracts.data]);
  const latestRun = (dataset: Dataset): QualityRun | undefined => {
    const version = dataset.versions.at(-1);
    return runs.data?.find((run) => run.dataset_version_id === version?.id);
  };
  const shown = (datasets.data ?? []).filter((dataset) => {
    const run = latestRun(dataset);
    const matchesText = `${dataset.name} ${dataset.description ?? ""}`.toLowerCase().includes(query.toLowerCase());
    return matchesText && (filter === "ALL" || run?.decision === filter);
  });
  const updateParam = (key: string, value: string) => startTransition(() => setParams((previous) => setSearchParam(previous, key, value)));

  return <div className="datasets-page">
    <section className="inventory-hero"><div><p className="mono-label">INPUT REGISTRY / IMMUTABLE VERSIONS</p><h1>DATASETS</h1></div><strong>{datasets.data?.length ?? "—"}<small> REGISTERED</small></strong></section>
    <section className="dataset-controls" aria-label="Dataset filters">
      <label>FILTER DATASETS<input type="search" value={params.get("q") ?? ""} onChange={(event) => updateParam("q", event.target.value)} placeholder="Name or description" /></label>
      <div className="range-switch on-orange" aria-label="Filter by latest decision">{decisions.map((value) => <button key={value} aria-pressed={filter === value} onClick={() => updateParam("decision", value === "ALL" ? "" : value)}>{value}</button>)}</div>
    </section>
    {datasets.isError && <p className="error-band" role="alert">DATASET INVENTORY COULD NOT LOAD. RETRY BY RELOADING THIS VIEW.</p>}
    {datasets.isLoading || runs.isLoading || contracts.isLoading ? <div className="page-skeleton" role="status"><i /><i /><i /></div> : <section className="dataset-service-list on-black" aria-label="Datasets">
      {shown.map((dataset, index) => {
        const version = dataset.versions.at(-1);
        const run = latestRun(dataset);
        const contract = run ? contractMap.get(run.contract_id) : undefined;
        return <Link className="dataset-service-row" key={dataset.id} to={`/datasets/${dataset.id}`}>
          <span className="service-index">{String(index + 1).padStart(2, "0")}</span>
          <span className="service-main"><strong>{dataset.name}</strong><small>{dataset.description || "NO DESCRIPTION RECORDED"}</small><span className="service-tags">
            {run ? <><StatusTag decision={run.decision} /><span className="pill-tag">SCORE {Number(run.score).toFixed(0)}</span></> : <span className="pill-tag">NO GATE RUN</span>}
            <span className="pill-tag">{contract ? `CONTRACT V${contract.version}` : "NO CONTRACT RUN"}</span>
            <span className="pill-tag">{run ? new Date(run.created_at).toLocaleString() : "NO RUN TIME"}</span>
            <span className="pill-tag">{version ? `${version.row_count.toLocaleString()} ROWS / V${version.version}` : "NO VERSION"}</span>
          </span>{run && <ScoreSegments score={Number(run.score)} />}</span>
          <span className="service-arrow" aria-hidden="true">↗</span>
        </Link>;
      })}
      {!shown.length && <div className="empty-dark"><strong>{datasets.data?.length ? "NO DATASETS MATCH THIS FILTER" : "NO DATASETS REGISTERED"}</strong><span>{datasets.data?.length ? "Clear the search or select ALL to restore the full inventory." : "Use the upload and gate workflow on Overview or run the seeded demo."}</span>{!datasets.data?.length && <Link to="/">OPEN QUALITY GATE ↗</Link>}</div>}
    </section>}
    {pending && <p className="mono-label">UPDATING FILTER</p>}
  </div>;
}

function DriftRows({ drift, warnThreshold, driftThreshold, onSelect }: { drift: DriftResult | undefined; warnThreshold: number; driftThreshold: number; onSelect: (column: string) => void }) {
  const rows = (drift?.details ?? []).map((detail) => {
    const value = asNumber(detail.psi) ?? asNumber(detail.divergence) ?? 0;
    return { detail, value, status: String(detail.status ?? "STABLE"), column: String(detail.column ?? "unknown") };
  }).sort((a, b) => ({ DRIFT: 0, WARN: 1, STABLE: 2 }[a.status as "DRIFT" | "WARN" | "STABLE"] ?? 3) - ({ DRIFT: 0, WARN: 1, STABLE: 2 }[b.status as "DRIFT" | "WARN" | "STABLE"] ?? 3) || b.value - a.value);
  const maximum = Math.max(driftThreshold * 1.5, ...rows.map((row) => row.value));
  return <div className="drift-panel on-black">
    <div className="section-heading on-black"><div><p className="mono-label">CONFIGURED THRESHOLDS / PSI</p><h2>DRIFT BY COLUMN</h2></div><span className="mono-label">WARN {warnThreshold} / DRIFT {driftThreshold}</span></div>
    {rows.map(({ detail, value, status, column }) => {
      const statistic = asNumber(detail.ks_statistic);
      const pvalue = asNumber(detail.ks_pvalue);
      const width = Math.min(100, value / maximum * 100);
      return <button className="drift-row" key={column} onClick={() => onSelect(column)} aria-label={`View distribution for ${column}`}>
        <span className="drift-column">{column}</span><span className="drift-meter" style={{ "--bar-width": `${width}%`, "--warn-position": `${warnThreshold / maximum * 100}%`, "--drift-position": `${driftThreshold / maximum * 100}%` } as React.CSSProperties}><i /></span>
        <span className="drift-measure">{value.toFixed(3)} {typeof detail.psi === "number" ? "PSI" : "JS"}</span>
        <span className="drift-effect">{statistic === null ? "D N/A" : `D ${statistic.toFixed(3)}`} / {pvalue === null ? "P N/A" : `P ${pvalue < 0.001 ? "<.001" : pvalue.toFixed(3)}`}</span>
        <span className="drift-status">{status}</span>
      </button>;
    })}
    {!rows.length && <p className="empty-dark inline-empty">NO DRIFT COMPARISON YET. RUN A GATE AFTER UPLOADING A SECOND VERSION.</p>}
  </div>;
}

function DatasetDetail({ datasetId }: { datasetId: string }) {
  const dataset = useQuery({ queryKey: ["dataset", datasetId], queryFn: () => api.dataset(datasetId) });
  const runs = useQuery({ queryKey: ["quality-runs", datasetId], queryFn: () => api.runs(200, datasetId) });
  const drift = useQuery({ queryKey: ["drift", datasetId], queryFn: () => api.drift(datasetId) });
  const trend = useQuery({ queryKey: ["score-trend", datasetId], queryFn: () => api.scoreTrend(datasetId, 200) });
  const contracts = useQuery({ queryKey: ["contracts"], queryFn: api.contracts });
  const incidents = useQuery({ queryKey: ["incidents"], queryFn: api.incidents });
  const gateConfig = useQuery({ queryKey: ["gate-config"], queryFn: api.gateConfig });
  const driftConfig = useQuery({ queryKey: ["drift-config"], queryFn: api.driftConfig });
  const [params, setParams] = useSearchParams();
  const [pending, startTransition] = useTransition();
  const item = dataset.data;
  const runItems = runs.data ?? [];
  const latestRun = runItems[0];
  const selectedRun = runItems.find((run) => run.id === params.get("run")) ?? latestRun;
  const currentVersion = selectedRun?.dataset_version_id ?? item?.versions.at(-1)?.id;
  const latestDrift = (drift.data ?? []).find((result) => result.current_version_id === selectedRun?.dataset_version_id)
    ?? (drift.data ?? []).at(-1);
  const selectedColumn = params.get("column") ?? "";
  const distribution = useQuery({
    queryKey: ["distribution", datasetId, selectedColumn, currentVersion],
    queryFn: () => api.distribution(datasetId, selectedColumn, currentVersion),
    enabled: Boolean(selectedColumn && currentVersion),
  });
  const contractMap = useMemo(() => new Map((contracts.data ?? []).map((contract) => [contract.id, contract])), [contracts.data]);
  const contract = latestRun ? contractMap.get(latestRun.contract_id) : undefined;
  const columns = Object.keys(contract?.spec.columns ?? {});
  const range = params.get("range") === "10" ? "10" : params.get("range") === "30d" ? "30d" : "all";
  const points = trend.data ?? [];
  const visiblePoints = useMemo(() => range === "10" ? points.slice(-10) : range === "30d" ? points.filter((point) => Date.parse(point.created_at) >= Date.now() - 30 * 86400000) : points, [points, range]);
  const incidentRunIds = new Set((incidents.data ?? []).filter((incident) => incident.dataset_id === datasetId).map((incident) => incident.latest_quality_run_id));
  const updateParam = (key: string, value: string) => setParams((previous) => setSearchParam(previous, key, value));

  if (dataset.isLoading) return <div className="page-skeleton" role="status"><i /><i /></div>;
  if (dataset.isError || !item) return <section className="error-section"><p className="mono-label">DATASET LOOKUP FAILED</p><h1>DATASET UNAVAILABLE</h1><Link to="/datasets">RETURN TO DATASETS ↗</Link></section>;
  const average = latestRun ? Number(latestRun.score) : 0;

  return <div className="dataset-detail-page">
    <Link className="back-action mono-label" to="/datasets">← DATASETS</Link>
    <section className="dataset-detail-hero"><div><p className="mono-label">DATASET / {item.id.slice(0, 8).toUpperCase()}</p><h1>{item.name}</h1><p>{item.description || "NO DESCRIPTION RECORDED"}</p></div><div className="detail-score"><span className="mono-label">LATEST QUALITY SCORE</span><strong>{latestRun ? average.toFixed(0) : "—"}<small>/ 100</small></strong>{latestRun && <StatusTag decision={latestRun.decision} />}</div></section>
    <section className="version-strip on-black"><div className="section-heading on-black"><div><p className="mono-label">IMMUTABLE INPUTS</p><h2>VERSION HISTORY</h2></div><span className="mono-label">{item.versions.length} VERSIONS</span></div><div className="version-rows">{[...item.versions].reverse().map((version) => {
      const run = runItems.find((candidate) => candidate.dataset_version_id === version.id);
      const versionContract = run ? contractMap.get(run.contract_id) : undefined;
      return <div className="version-row" key={version.id}><strong>V{version.version}</strong><span>{version.row_count.toLocaleString()} ROWS</span><time>{new Date(version.created_at).toLocaleString()}</time><span>{versionContract ? `${versionContract.name} / V${versionContract.version}` : "NO CONTRACT"}</span>{run ? <StatusTag decision={run.decision} /> : <span className="pill-tag">NO GATE RUN</span>}</div>;
    })}</div></section>
    <section className="detail-trend on-black"><div className="section-heading on-black"><div><p className="mono-label">RUNS / SCORE OUT OF 100</p><h2>QUALITY TREND</h2></div><div className="range-switch">{(["10", "30d", "all"] as const).map((value) => <button key={value} aria-pressed={range === value} onClick={() => startTransition(() => updateParam("range", value))}>{value === "10" ? "LAST 10" : value === "30d" ? "30 DAYS" : "ALL"}</button>)}</div></div>{gateConfig.data && <ScoreTrendChart points={visiblePoints} passMinimum={gateConfig.data.pass_minimum} blockBelow={gateConfig.data.block_below} incidentRunIds={incidentRunIds} />}{pending && <p className="mono-label">UPDATING RANGE</p>}</section>
    <CheckMatrix runs={runItems} dataset={item} />
    <DriftRows drift={latestDrift} warnThreshold={driftConfig.data?.psi_warn ?? 0.1} driftThreshold={driftConfig.data?.psi_drift ?? 0.25} onSelect={(column) => updateParam("column", column)} />
    <section className="distribution-panel on-black" aria-labelledby="distribution-title"><div className="section-heading on-black"><div><p className="mono-label">REFERENCE VS CURRENT / MAX 10,000 ROWS PER VERSION</p><h2 id="distribution-title">DISTRIBUTION</h2></div><label className="column-select">COLUMN<select value={selectedColumn} onChange={(event) => updateParam("column", event.target.value)}><option value="">SELECT A COLUMN</option>{columns.map((column) => <option key={column} value={column}>{column}</option>)}</select></label></div>
      {distribution.isLoading && selectedColumn && <p className="chart-loading">SAMPLING STORED VERSIONS</p>}
      {distribution.isError && <p className="chart-loading" role="alert">DISTRIBUTION COULD NOT BE LOADED. CHECK THE COLUMN AND VERSION.</p>}
      {distribution.data && <DistributionChart data={distribution.data} />}
      {!selectedColumn && <p className="chart-loading">SELECT A COLUMN ABOVE OR FROM THE DRIFT TABLE.</p>}
    </section>
    {latestRun && <div className="incident-links"><span className="mono-label">RELATED INCIDENTS</span>{(incidents.data ?? []).filter((incident) => incident.dataset_id === datasetId).map((incident) => <Link key={incident.id} to={`/incidents/${incident.id}`}>{incident.title} / {incident.status} ↗</Link>)}{!(incidents.data ?? []).some((incident) => incident.dataset_id === datasetId) && <span className="mono-label">NO INCIDENTS LINKED</span>}</div>}
  </div>;
}

export default function Datasets() {
  const { datasetId } = useParams();
  return datasetId ? <DatasetDetail datasetId={datasetId} /> : <DatasetList />;
}
