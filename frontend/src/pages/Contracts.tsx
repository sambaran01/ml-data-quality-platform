import { useDeferredValue, useState, useTransition } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api, type Contract } from "../api/client";
import { setSearchParam } from "../lib/searchParams";

function ContractRules({ contract }: { contract: Contract }) {
  return <div className="contract-rules">{Object.entries(contract.spec.columns).map(([column, rule]) => <article className="contract-rule" key={column}>
    <div><strong>{column}</strong><span className="rule-type">{rule.type.toUpperCase()}</span></div>
    <div className="contract-tags"><span className={rule.nullable ? "contract-tag" : "contract-tag required"}>{rule.nullable ? "NULLABLE" : "REQUIRED"}</span>{rule.unique && <span className="contract-tag">UNIQUE</span>}{rule.minimum !== undefined && rule.minimum !== null && <span className="contract-tag">MIN {rule.minimum}</span>}{rule.maximum !== undefined && rule.maximum !== null && <span className="contract-tag">MAX {rule.maximum}</span>}{rule.max_missing_pct !== undefined && rule.max_missing_pct !== null && <span className="contract-tag">MISSING ≤ {rule.max_missing_pct}%</span>}{rule.regex && <span className="contract-tag">REGEX RULE</span>}{rule.allowed_values && <span className="contract-tag">{rule.allowed_values.length} ALLOWED VALUES</span>}</div>
    {rule.allowed_values && <p className="allowed-values">{rule.allowed_values.map(String).join(" / ")}</p>}
  </article>)}</div>;
}

function ContractList() {
  const query = useQuery({ queryKey: ["contracts"], queryFn: api.contracts });
  const [params, setParams] = useSearchParams();
  const [pending, startTransition] = useTransition();
  const filter = useDeferredValue(params.get("q") ?? "");
  const contracts = (query.data ?? []).filter((contract) => `${contract.name} ${contract.content_hash}`.toLowerCase().includes(filter.toLowerCase()));
  return <div className="contracts-page">
    <section className="inventory-hero"><div><p className="mono-label">GIT YAML / CONTENT HASHED / VERSIONED</p><h1>CONTRACTS</h1></div><strong>{query.data?.length ?? "—"}<small> VERSIONS</small></strong></section>
    <label className="contract-filter">FILTER CONTRACTS<input type="search" value={params.get("q") ?? ""} placeholder="Contract name or hash" onChange={(event) => startTransition(() => setParams((previous) => setSearchParam(previous, "q", event.target.value)))} /></label>
    {query.isError && <p className="error-band" role="alert">CONTRACT INDEX COULD NOT LOAD. RELOAD THIS VIEW TO RETRY.</p>}
    {query.isLoading ? <div className="page-skeleton" role="status"><i /><i /></div> : <section className="contract-index on-black" aria-label="Stored contracts">
      <div className="contract-index-head"><span>CONTRACT / SOURCE HASH</span><span>VERSION</span><span>FIELDS</span><span>CREATED</span></div>
      {contracts.map((contract, index) => <Link className="contract-row" key={contract.id} to={`/contracts/${encodeURIComponent(contract.name)}/versions/${contract.version}`}>
        <span className="contract-index-number">{String(index + 1).padStart(2, "0")}</span><span className="contract-name"><strong>{contract.name}</strong><small>SHA-256 / {contract.content_hash.slice(0, 18)}…</small></span><span>V{contract.version}</span><span>{Object.keys(contract.spec.columns).length} FIELDS</span><time>{new Date(contract.created_at).toLocaleDateString()}</time><b aria-hidden="true">↗</b>
      </Link>)}
      {!contracts.length && <div className="empty-dark"><strong>{query.data?.length ? "NO CONTRACTS MATCH" : "NO CONTRACTS STORED"}</strong><span>{query.data?.length ? "Clear the filter to show all saved contract versions." : "Run the demo seed to register a YAML contract."}</span></div>}
    </section>}
    {pending && <p className="mono-label">FILTERING CONTRACTS</p>}
  </div>;
}

function ContractDetail({ name, version }: { name: string; version: number }) {
  const navigate = useNavigate();
  const [copied, setCopied] = useState(false);
  const contract = useQuery({ queryKey: ["contract", name, version], queryFn: () => api.contract(name, version) });
  if (contract.isLoading) return <div className="page-skeleton" role="status"><i /><i /></div>;
  if (contract.isError || !contract.data) return <section className="error-section"><p className="mono-label">CONTRACT VERSION LOOKUP FAILED</p><h1>CONTRACT UNAVAILABLE</h1><button className="text-action" onClick={() => navigate("/contracts")}>RETURN TO CONTRACTS</button></section>;
  const item = contract.data;
  const copy = async () => {
    await navigator.clipboard.writeText(item.content);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1200);
  };
  return <div className="contract-detail-page">
    <Link className="back-action mono-label" to="/contracts">← CONTRACTS</Link>
    <section className="contract-detail-hero"><div><p className="mono-label">VALIDATED DATA CONTRACT / VERSION {item.version}</p><h1>{item.name}</h1><p>YAML source / immutable content hash / {Object.keys(item.spec.columns).length} fields</p></div><span className="contract-valid">VALIDATED / V{item.version}</span></section>
    <div className="contract-detail-grid">
      <section className="contract-rules-block on-black"><div className="section-heading on-black"><div><p className="mono-label">FIELD EXPECTATIONS</p><h2>COLUMN RULES</h2></div></div><ContractRules contract={item} />
        <dl className="contract-metadata"><div><dt>MINIMUM ROWS</dt><dd>{item.spec.min_rows ?? "UNSET"}</dd></div><div><dt>MAXIMUM ROWS</dt><dd>{item.spec.max_rows ?? "UNSET"}</dd></div><div><dt>DUPLICATE ROWS</dt><dd>{item.spec.allow_duplicates ? "ALLOWED" : "REJECTED"}</dd></div></dl>
      </section>
      <section className="contract-source on-black"><div className="section-heading on-black"><div><p className="mono-label">SHA-256 / {item.content_hash.slice(0, 24)}…</p><h2>SOURCE YAML</h2></div><button className="text-action on-dark" onClick={() => void copy()}>{copied ? "COPIED" : "COPY SOURCE"}</button></div><pre>{item.content}</pre></section>
    </div>
  </div>;
}

export default function Contracts() {
  const { name, version } = useParams();
  return name && version ? <ContractDetail name={name} version={Number(version)} /> : <ContractList />;
}
