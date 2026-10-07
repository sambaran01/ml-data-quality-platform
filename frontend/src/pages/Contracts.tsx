import { useEffect, useState } from "react";
import { ArrowLeft, Braces, Check, ChevronRight, Clipboard, FileText, ShieldCheck } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type Contract } from "../api/client";

export default function Contracts() {
  const { name, version } = useParams();
  const navigate = useNavigate();
  const [contracts, setContracts] = useState<Contract[]>([]);
  const [selected, setSelected] = useState<Contract | null>(null);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    api.contracts().then((items) => setContracts(items))
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "Could not load contracts"));
  }, []);
  useEffect(() => {
    if (!name || !version) { setSelected(null); return; }
    api.contract(name, Number(version)).then(setSelected)
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "Could not load contract"));
  }, [name, version]);
  const copySource = async () => {
    if (!selected) return;
    await navigator.clipboard.writeText(selected.content);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1400);
  };

  if (error) return <div className="notice error">Could not load contracts: {error}</div>;
  if (name && version && !selected) return <div className="chart-empty">Loading contract…</div>;
  if (selected) return <>
    <button className="back-link" onClick={() => navigate("/contracts")}><ArrowLeft size={15} /> Contracts</button>
    <div className="page-heading"><div><div className="eyebrow">VALIDATED CONTRACT · VERSION {selected.version}</div><h1>{selected.name}</h1><p>Immutable YAML source and parsed quality rules.</p></div><span className="contract-valid"><ShieldCheck size={15} /> VALIDATED</span></div>
    <div className="contract-detail-grid">
      <section className="panel"><div className="panel-heading"><div><h2>Column rules</h2><p>{Object.keys(selected.spec.columns).length} fields · content hash {selected.content_hash.slice(0, 12)}</p></div><Braces size={17} color="#71817a" /></div>
        <div className="contract-rules">{Object.entries(selected.spec.columns).map(([column, rule]) => <div className="contract-rule" key={column}><div className="rule-name"><strong>{column}</strong><span>{String(rule.type)}</span></div><div className="rule-options">{rule.nullable === false && <span className="rule-tag required">REQUIRED</span>}{rule.unique === true && <span className="rule-tag">UNIQUE</span>}{Array.isArray(rule.allowed_values) && <span className="rule-tag">{rule.allowed_values.length} ALLOWED VALUES</span>}{typeof rule.minimum === "number" && <span className="rule-tag">MIN {rule.minimum}</span>}{typeof rule.maximum === "number" && <span className="rule-tag">MAX {rule.maximum}</span>}{typeof rule.max_missing_pct === "number" && <span className="rule-tag">NULL ≤ {rule.max_missing_pct}%</span>}{typeof rule.regex === "string" && <span className="rule-tag">PATTERN</span>}</div>{Array.isArray(rule.allowed_values) && <small className="allowed-values">{rule.allowed_values.join(" · ")}</small>}</div>)}</div>
        <div className="contract-meta"><div><span>MINIMUM ROWS</span><strong>{selected.spec.min_rows ?? "Not set"}</strong></div><div><span>MAXIMUM ROWS</span><strong>{selected.spec.max_rows ?? "Not set"}</strong></div><div><span>DUPLICATES</span><strong>{selected.spec.allow_duplicates ? "Allowed" : "Rejected"}</strong></div></div>
      </section>
      <section className="panel contract-source"><div className="panel-heading"><div><h2>Source YAML</h2><p>SHA-256 · {selected.content_hash.slice(0, 24)}…</p></div><button className="icon-button" onClick={() => void copySource()} aria-label="Copy YAML" title="Copy YAML">{copied ? <Check size={15} /> : <Clipboard size={15} />}</button></div><pre>{selected.content}</pre></section>
    </div>
  </>;

  return <>
    <div className="page-heading"><div><div className="eyebrow">DATA POLICIES</div><h1>Contracts</h1><p>Versioned YAML expectations applied by the quality gate.</p></div><span className="inventory-total"><FileText size={15} />{contracts.length} versions</span></div>
    <div className="panel table-panel"><div className="table-head contract-columns"><span>CONTRACT</span><span>VERSION</span><span>COLUMNS</span><span>CREATED</span><span /></div>
      {contracts.map((contract) => <Link key={contract.id} to={`/contracts/${encodeURIComponent(contract.name)}/versions/${contract.version}`} className="table-row contract-columns dataset-link"><span className="dataset-name"><span className="small-icon"><FileText size={15} /></span><span><strong>{contract.name}</strong><small>{contract.content_hash.slice(0, 14)}…</small></span></span><span className="table-value">v{contract.version}</span><span className="table-value">{Object.keys(contract.spec.columns).length} fields</span><span className="table-date">{new Date(contract.created_at).toLocaleDateString()}</span><ChevronRight size={16} className="row-chevron" /></Link>)}
      {!contracts.length && <div className="blank-slate"><FileText size={22} /><strong>No contracts stored</strong><span>Seed the demo to register its customer data contract.</span></div>}
    </div>
  </>;
}
