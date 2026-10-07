"""Frame-level drift orchestration over pure numeric and categorical metrics."""

from typing import Any

import pandas as pd
from pydantic import BaseModel

from app.drift.categorical import compare_categorical
from app.drift.config import DriftConfig
from app.drift.numeric import compare_numeric
from app.quality.checks import CheckResult
from app.quality.contracts import ContractSpec


class DriftAssessment(BaseModel):
    """Combined per-column evidence and one score-ready drift check."""

    check_result: CheckResult
    drift_detected: bool
    details: list[dict[str, Any]]


def compare_frames(
    reference: pd.DataFrame,
    current: pd.DataFrame,
    contract: ContractSpec,
    config: DriftConfig,
) -> DriftAssessment:
    """Compare every contract column present in both reference and current data."""
    details: list[dict[str, Any]] = []
    for name, rule in contract.columns.items():
        if name not in reference or name not in current:
            continue
        if rule.type in {"integer", "number"}:
            metric = compare_numeric(reference[name].to_numpy(), current[name].to_numpy(), config)
            details.append({"column": name, "kind": "numeric", **metric.model_dump()})
        else:
            metric = compare_categorical(reference[name].tolist(), current[name].tolist(), config)
            details.append({"column": name, "kind": "categorical", **metric.model_dump()})

    changed = [item["column"] for item in details if item["status"] != "STABLE"]
    drift_detected = any(item["drift_detected"] for item in details)
    status = "WARN" if changed else "PASS"
    check = CheckResult(
        check_name="drift",
        status=status,
        severity="WARN" if changed else "INFO",
        expected=config.model_dump(),
        observed=details,
        affected_columns=changed,
        message=(
            f"Distribution change observed in: {changed}"
            if changed
            else "No configured drift threshold was exceeded."
        ),
    )
    return DriftAssessment(check_result=check, drift_detected=drift_detected, details=details)


def skipped_drift_check() -> CheckResult:
    """Explain that this is a first healthy version without a comparison baseline."""
    return CheckResult(
        check_name="drift",
        status="PASS",
        severity="INFO",
        expected="a prior healthy or pinned reference version",
        observed="no reference version available",
        affected_columns=[],
        message="Drift comparison skipped because no reference version is available.",
    )
