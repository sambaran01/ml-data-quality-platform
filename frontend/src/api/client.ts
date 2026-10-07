const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000").replace(/\/$/, "");
const TOKEN_KEY = "datagate.access_token";

export interface AuthContext { subject: string; role: "Admin" | "Engineer" | "Viewer"; }

export function getAuthContext(): AuthContext | null {
  const token = getAccessToken();
  if (!token) return null;
  try {
    const payload = token.split(".")[1];
    if (!payload) return null;
    const normalized = payload.replace(/-/g, "+").replace(/_/g, "/").padEnd(Math.ceil(payload.length / 4) * 4, "=");
    const claims = JSON.parse(atob(normalized)) as { sub?: unknown; role?: unknown };
    if (typeof claims.sub !== "string" || !["Admin", "Engineer", "Viewer"].includes(String(claims.role))) return null;
    return { subject: claims.sub, role: claims.role as AuthContext["role"] };
  } catch {
    return null;
  }
}

export function getAccessToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function clearAccessToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

export interface DatasetVersion {
  id: string;
  version: number;
  content_hash: string;
  row_count: number;
  created_at: string;
}

export interface Dataset {
  id: string;
  name: string;
  description: string | null;
  created_at: string;
  versions: DatasetVersion[];
}

export interface CheckResult {
  id: string;
  check_name: string;
  status: "PASS" | "WARN" | "FAIL";
  severity: string;
  expected: unknown;
  observed: unknown;
  affected_columns: string[];
  message: string;
  awarded_points: string;
  possible_points: string;
}

export interface QualityRun {
  id: string;
  dataset_version_id: string;
  contract_id: string;
  decision: "PASS" | "WARN" | "BLOCK";
  score: string;
  reasons: string[];
  created_at: string;
  check_results: CheckResult[];
}

export interface DriftResult {
  id: string;
  reference_version_id: string;
  current_version_id: string;
  drift_detected: boolean;
  details: Array<Record<string, unknown>>;
  created_at: string;
}

export interface IncidentEvent {
  id: string;
  event_type: string;
  from_status: string | null;
  to_status: string | null;
  actor: string;
  reason: string | null;
  created_at: string;
}

export interface Incident {
  id: string;
  dataset_id: string;
  contract_id: string;
  first_quality_run_id: string;
  latest_quality_run_id: string;
  check_name: string;
  title: string;
  description: string;
  severity: string;
  status: "OPEN" | "ACKNOWLEDGED" | "RESOLVED" | "IGNORED";
  occurrence_count: number;
  created_at: string;
  updated_at: string;
  events: IncidentEvent[];
}

export interface Contract {
  id: string;
  name: string;
  version: number;
  content: string;
  content_hash: string;
  created_at: string;
  spec: ContractSpec;
}

export interface ColumnContract {
  type: "integer" | "number" | "string" | "boolean";
  nullable: boolean;
  minimum?: number | null;
  maximum?: number | null;
  allowed_values?: Array<string | number | boolean> | null;
  regex?: string | null;
  unique: boolean;
  max_missing_pct?: number | null;
}

export interface ContractSpec {
  name: string;
  version: number;
  min_rows?: number | null;
  max_rows?: number | null;
  allow_duplicates: boolean;
  columns: Record<string, ColumnContract>;
}

export interface DashboardSummary {
  dataset_count: number;
  quality_run_count: number;
  open_incident_count: number;
  blocked_run_count: number;
  recent_runs: QualityRun[];
}

export interface ScorePoint {
  run_id: string;
  dataset_id: string;
  dataset_name: string;
  version: number;
  score: number;
  decision: string;
  created_at: string;
}

export interface GateConfig { pass_minimum: number; block_below: number; }
export interface DriftConfig { psi_warn: number; psi_drift: number; }

export interface DistributionBin {
  label: string;
  lower: number | null;
  upper: number | null;
  reference_count: number;
  current_count: number;
}

export interface DistributionComparison {
  column: string;
  kind: "numeric" | "categorical";
  reference_version_id: string | null;
  current_version_id: string;
  reference_sample_count: number;
  current_sample_count: number;
  truncated: boolean;
  bins: DistributionBin[];
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getAccessToken();
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...init?.headers,
    },
  });
  if (!response.ok) {
    if (response.status === 401 && !path.startsWith("/auth/")) {
      clearAccessToken();
      window.dispatchEvent(new Event("datagate-auth"));
    }
    const detail = await response.json().catch(() => null) as { detail?: string } | null;
    throw new Error(detail?.detail ?? `Request failed (${response.status})`);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const api = {
  login: async (username: string, password: string) => {
    const result = await request<{ access_token: string; token_type: string; role: string }>(
      "/auth/login", { method: "POST", body: JSON.stringify({ username, password }) },
    );
    localStorage.setItem(TOKEN_KEY, result.access_token);
    window.dispatchEvent(new Event("datagate-auth"));
    return result;
  },
  health: () => request<{ status: string }>("/health"),
  summary: () => request<DashboardSummary>("/dashboard/summary"),
  datasets: () => request<Dataset[]>("/datasets"),
  dataset: (id: string) => request<Dataset>(`/datasets/${id}`),
  runs: (limit = 100, datasetId?: string) => request<QualityRun[]>(`/quality-runs?limit=${limit}${datasetId ? `&dataset_id=${datasetId}` : ""}`),
  run: (id: string) => request<QualityRun>(`/quality-runs/${id}`),
  gateConfig: () => request<GateConfig>("/dashboard/config"),
  driftConfig: () => request<DriftConfig>("/dashboard/drift-config"),
  scoreTrend: (datasetId?: string, limit = 200) => request<ScorePoint[]>(`/dashboard/score-trend?limit=${limit}${datasetId ? `&dataset_id=${datasetId}` : ""}`),
  distribution: (datasetId: string, column: string, currentVersionId?: string, referenceVersionId?: string) => {
    const params = new URLSearchParams({ column });
    if (currentVersionId) params.set("current_version_id", currentVersionId);
    if (referenceVersionId) params.set("reference_version_id", referenceVersionId);
    return request<DistributionComparison>(`/datasets/${datasetId}/distribution?${params}`);
  },
  registerDataset: (name: string, description?: string) => request<Dataset>("/datasets", { method: "POST", body: JSON.stringify({ name, description }) }),
  uploadVersion: (datasetId: string, csv: string) => request<DatasetVersion>(`/datasets/${datasetId}/versions`, {
    method: "POST", headers: { "Content-Type": "text/csv" }, body: csv,
  }),
  runGate: (datasetVersionId: string, contractName: string) => request<{ decision: "PASS" | "WARN" | "BLOCK"; score: number; reasons: string[]; run_id: string }>("/pipeline/quality-gate", { method: "POST", body: JSON.stringify({ dataset_version_id: datasetVersionId, contract_name: contractName }) }),
  drift: (datasetId: string) => request<DriftResult[]>(`/datasets/${datasetId}/drift-runs`),
  incidents: () => request<Incident[]>("/incidents"),
  incident: (id: string) => request<Incident>(`/incidents/${id}`),
  transitionIncident: (id: string, to_status: "ACKNOWLEDGED" | "RESOLVED" | "IGNORED", reason?: string) => request<Incident>(`/incidents/${id}/transitions`, { method: "POST", body: JSON.stringify({ to_status, actor: "dashboard", reason }) }),
  contracts: () => request<Contract[]>("/contracts"),
  contract: (name: string, version: number) => request<Contract>(`/contracts/${encodeURIComponent(name)}/versions/${version}`),
};
