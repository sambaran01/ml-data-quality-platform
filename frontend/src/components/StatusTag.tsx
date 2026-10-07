export type Decision = "PASS" | "WARN" | "BLOCK";

export function decisionPattern(decision: Decision): "solid" | "hatched" | "outlined" {
  if (decision === "PASS") return "solid";
  if (decision === "WARN") return "hatched";
  return "outlined";
}

export function StatusTag({ decision }: { decision: Decision }) {
  return <span className={`status-tag ${decisionPattern(decision)}`} aria-label={`Decision: ${decision}`}><span aria-hidden="true">{decision === "WARN" ? "//// " : ""}</span>{decision}</span>;
}
