import { useSearchParams } from "react-router-dom";
import type { CheckResult, Dataset, QualityRun } from "../api/client";
import { setSearchParam } from "../lib/searchParams";

const rows = [
  ["schema", "schema"], ["type", "type"], ["null", "missingness"], ["range", "range"],
  ["categorical", "categorical"], ["duplicates", "duplicates"], ["uniqueness", "uniqueness"],
  ["row count", "row_count"], ["drift", "drift"],
] as const;

function cellStatus(result?: CheckResult): { label: string; pattern: string; title: string } {
  if (!result) return { label: "—", pattern: "cell-empty", title: "No evidence recorded" };
  const pattern = result.status === "PASS" ? "cell-pass" : result.status === "WARN" ? "cell-warn" : "cell-fail";
  return { label: result.status === "PASS" ? "P" : result.status === "WARN" ? "W" : "F", pattern, title: `${result.status}: ${result.message}` };
}

function jsonValue(value: unknown): string {
  if (value === null || value === undefined) return "NOT RECORDED";
  if (typeof value === "string") return value;
  return JSON.stringify(value, null, 2);
}

export default function CheckMatrix({ runs, dataset }: { runs: QualityRun[]; dataset: Dataset }) {
  const [params, setParams] = useSearchParams();
  const columns = [...runs].sort((a, b) => Date.parse(a.created_at) - Date.parse(b.created_at)).slice(-10);
  const selectedRunId = params.get("run");
  const selectedCheck = params.get("check");
  const selected = columns.find((run) => run.id === selectedRunId);
  const evidence = selected?.check_results.find((result) => result.check_name === selectedCheck);
  const versionLabel = (run: QualityRun) => dataset.versions.find((version) => version.id === run.dataset_version_id)?.version ?? "?";

  function selectCell(run: QualityRun, checkName: string): void {
    setParams(setSearchParam(setSearchParam(params, "run", run.id), "check", checkName));
  }

  return <section className="matrix-section" aria-labelledby="matrix-title">
    <div className="section-heading"><div><p className="mono-label">EVIDENCE BY VERSION</p><h2 id="matrix-title">CHECK MATRIX</h2></div><p className="mono-label">P PASS / W WARN / F FAIL</p></div>
    <div className="matrix-scroll" role="region" aria-label="Check evidence matrix" tabIndex={0}>
      <table className="check-matrix"><thead><tr><th scope="col">CHECK</th>{columns.map((run) => <th scope="col" key={run.id}><span>V{versionLabel(run)}</span><small>{new Date(run.created_at).toLocaleDateString()}</small></th>)}</tr></thead>
        <tbody>{rows.map(([label, key]) => <tr key={key}><th scope="row">{label.toUpperCase()}</th>{columns.map((run) => {
          const result = run.check_results.find((item) => item.check_name === key || (key === "missingness" && item.check_name === "null"));
          const state = cellStatus(result);
          return <td key={run.id}><button type="button" className={`matrix-cell ${state.pattern}${selectedRunId === run.id && selectedCheck === key ? " is-selected" : ""}`} aria-label={`Version ${versionLabel(run)}, ${label}: ${result?.status ?? "no data"}`} title={state.title} onClick={() => selectCell(run, key)}>{state.label}</button></td>;
        })}</tr>)}</tbody>
      </table>
    </div>
    {evidence ? <aside className="evidence-panel on-black" aria-live="polite">
      <div className="evidence-heading"><p className="mono-label">V{selected ? versionLabel(selected) : "?"} / {evidence.check_name.toUpperCase()}</p><button className="text-action on-dark" onClick={() => { const next = new URLSearchParams(params); next.delete("check"); next.delete("run"); setParams(next); }}>CLOSE EVIDENCE</button></div>
      <p>{evidence.message}</p><dl><div><dt>EXPECTED</dt><dd><pre>{jsonValue(evidence.expected)}</pre></dd></div><div><dt>OBSERVED</dt><dd><pre>{jsonValue(evidence.observed)}</pre></dd></div><div><dt>AFFECTED COLUMNS</dt><dd>{evidence.affected_columns.join(", ") || "DATASET LEVEL"}</dd></div></dl>
    </aside> : <p className="mono-label matrix-hint">SELECT A MATRIX CELL TO OPEN ITS SAVED EXPECTED AND OBSERVED EVIDENCE.</p>}
  </section>;
}
