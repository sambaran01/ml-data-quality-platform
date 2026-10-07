import { useEffect, useState } from "react";
import { ArrowLeft, Boxes, ChevronRight, CircleHelp, Database, Rows3 } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, type Dataset, type DriftResult, type QualityRun, type ScorePoint } from "../api/client";

function DatasetList() {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [runs, setRuns] = useState<QualityRun[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    Promise.all([api.datasets(), api.runs()]).then(([items, qualityRuns]) => {
      setDatasets(items);
      setRuns(qualityRuns);
    }).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "Could not load datasets"));
  }, []);

  return <>
    <div className="page-heading"><div><div className="eyebrow">DATA INVENTORY</div><h1>Datasets</h1><p>Versioned inputs registered with the quality gate.</p></div><div className="inventory-total"><Database size={15} />{datasets.length} datasets</div></div>
    {error && <div className="notice error">Could not load datasets: {error}</div>}
    <div className="panel table-panel"><div className="table-head dataset-columns"><span>DATASET</span><span>VERSIONS</span><span>ROWS · LATEST</span><span>LATEST GATE</span><span /></div>
      {datasets.map((dataset) => {
        const latestVersion = dataset.versions.at(-1);
        const latestRun = runs.find((run) => run.dataset_version_id === latestVersion?.id);
        return <Link className="table-row dataset-columns dataset-link" key={dataset.id} to={`/datasets/${dataset.id}`}>
          <span className="dataset-name"><span className="small-icon"><Database size={15} /></span><span><strong>{dataset.name}</strong><small>{dataset.description || "No description"}</small></span></span>
          <span className="table-value">{dataset.versions.length} <small>{dataset.versions.length === 1 ? "version" : "versions"}</small></span>
          <span className="table-value">{latestVersion?.row_count.toLocaleString() ?? "—"}</span>
          <span>{latestRun ? <span className={`decision-badge ${latestRun.decision.toLowerCase()}`}>{latestRun.decision} · {Number(latestRun.score).toFixed(0)}</span> : <span className="soft-label">NOT RUN</span>}</span>
          <ChevronRight size={16} className="row-chevron" />
        </Link>;
      })}
      {!datasets.length && !error && <div className="blank-slate"><Boxes size={22} /><strong>No datasets registered</strong><span>Run the demo seeder to populate the workspace.</span></div>}
    </div>
  </>;
}

function DatasetDetail({ datasetId }: { datasetId: string }) {
  const navigate = useNavigate();
  const [dataset, setDataset] = useState<Dataset | null>(null);
  const [runs, setRuns] = useState<QualityRun[]>([]);
  const [drift, setDrift] = useState<DriftResult[]>([]);
  const [trend, setTrend] = useState<ScorePoint[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    Promise.all([api.dataset(datasetId), api.runs(100, datasetId), api.drift(datasetId), api.scoreTrend(datasetId)])
      .then(([item, qualityRuns, driftRuns, scorePoints]) => {
        setDataset(item); setRuns(qualityRuns); setDrift(driftRuns); setTrend(scorePoints);
      })
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "Could not load dataset"));
  }, [datasetId]);

  if (error) return <><button className="back-link" onClick={() => navigate("/datasets")}><ArrowLeft size={15} /> Datasets</button><div className="notice error">Could not load dataset: {error}</div></>;
  if (!dataset) return <div className="chart-empty">Loading dataset…</div>;
  const latest = runs[0];
  const latestDrift = drift.at(-1);
  const versionName = (versionId: string) => dataset.versions.find((version) => version.id === versionId)?.version;

  return <>
    <button className="back-link" onClick={() => navigate("/datasets")}><ArrowLeft size={15} /> Datasets</button>
    <div className="page-heading dataset-detail-heading"><div><div className="eyebrow">DATASET DETAIL</div><h1>{dataset.name}</h1><p>{dataset.description || "Version history and quality results"}</p></div>
      {latest && <span className={`decision-badge prominent ${latest.decision.toLowerCase()}`}>{latest.decision} · {Number(latest.score).toFixed(0)} / 100</span>}
    </div>
    <div className="detail-stats"><div><Rows3 size={15} /><span><strong>{dataset.versions.length}</strong> versions</span></div><div><Database size={15} /><span><strong>{dataset.versions.at(-1)?.row_count.toLocaleString() ?? 0}</strong> latest rows</span></div><div><CircleHelp size={15} /><span><strong>{runs.length}</strong> gate runs</span></div></div>
    <div className="dataset-detail-grid">
      <section className="panel"><div className="panel-heading"><div><h2>Version history</h2><p>Immutable uploaded snapshots and gate decisions</p></div></div>
        <div className="version-list">{[...dataset.versions].reverse().map((version) => {
          const run = runs.find((item) => item.dataset_version_id === version.id);
          return <div className="version-row" key={version.id}><span className="version-number">v{version.version}</span><span className="version-content"><strong>{version.row_count.toLocaleString()} rows</strong><small>{new Date(version.created_at).toLocaleString()}</small></span>{run && <><span className={`decision-badge ${run.decision.toLowerCase()}`}>{run.decision}</span><span className="version-score">{Number(run.score).toFixed(0)}</span></>}<span className="version-hash">{version.content_hash.slice(0, 8)}</span></div>;
        })}</div>
      </section>
      <section className="panel trend-panel"><div className="panel-heading"><div><h2>Quality score</h2><p>Run history for this dataset</p></div><span className="unit-label">/ 100</span></div>
        {trend.length ? <div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><LineChart data={trend} margin={{ top: 12, right: 10, left: -18, bottom: 2 }}><CartesianGrid stroke="#e8eeeb" vertical={false} /><XAxis dataKey="version" tickFormatter={(value) => `v${value}`} tick={{ fill: "#87948f", fontSize: 10 }} axisLine={false} tickLine={false} /><YAxis domain={[0, 100]} tick={{ fill: "#87948f", fontSize: 10 }} axisLine={false} tickLine={false} /><Tooltip formatter={(value) => [`${value}/100`, "Score"]} /><Line type="monotone" dataKey="score" stroke="#118463" strokeWidth={2.5} dot={{ r: 4, fill: "#118463", strokeWidth: 0 }} /></LineChart></ResponsiveContainer></div> : <div className="chart-empty">No scores recorded</div>}
      </section>
    </div>
    <section className="panel detail-section"><div className="panel-heading"><div><h2>Checks & drift</h2><p>Evidence from the latest quality run and stored reference comparison</p></div></div>
      {latest?.check_results.length ? <div className="checks-grid">{latest.check_results.map((check) => <div className="check-row" key={check.id}><span className={`check-status ${check.status.toLowerCase()}`} /><span className="check-name"><strong>{check.check_name.replaceAll("_", " ")}</strong><small>{check.affected_columns.join(", ") || "Dataset-level check"}</small></span><span className="check-message">{check.message}</span><span className={`soft-label ${check.severity.toLowerCase()}`}>{check.severity}</span></div>)}</div> : <div className="list-empty">No check results available.</div>}
      <div className="drift-block"><div className="drift-title"><span>Drift comparison</span>{latestDrift && <small>v{versionName(latestDrift.reference_version_id)} to v{versionName(latestDrift.current_version_id)}</small>}</div>
        {latestDrift?.details.length ? <div className="drift-grid">{latestDrift.details.map((detail, index) => {
          const value = typeof detail.psi === "number" ? detail.psi : typeof detail.divergence === "number" ? detail.divergence : 0;
          const metric = typeof detail.psi === "number" ? "PSI" : "JS divergence";
          return <div className="drift-metric" key={`${String(detail.column)}-${index}`}><span>{String(detail.column)}</span><strong>{value.toFixed(3)}</strong><small>{metric} · {String(detail.status ?? "STABLE")}</small><div className="drift-meter"><i style={{ width: `${Math.max(4, Math.min(100, value * 100))}%` }} /></div></div>;
        })}</div> : <div className="list-empty">No persisted drift comparisons.</div>}
      </div>
    </section>
    <div className="detail-footnote"><ChevronRight size={13} /> Latest run checks are shown; version history retains all gate decisions.</div>
  </>;
}

export default function Datasets() {
  const { datasetId } = useParams();
  return datasetId ? <DatasetDetail datasetId={datasetId} /> : <DatasetList />;
}
