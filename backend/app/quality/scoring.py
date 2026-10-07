"""Explainable weighted scoring for individual quality check results."""

from typing import Literal
from uuid import uuid4

from pydantic import BaseModel

from app.quality.checks import CheckResult
from app.quality.config import QualityConfig


class GateResult(BaseModel):
    decision: Literal["PASS", "WARN", "BLOCK"]
    score: float
    reasons: list[str]
    run_id: str


def score_results(results: list[CheckResult], config: QualityConfig) -> GateResult:
    """Apply configured check weights and keep each contribution visible to callers."""
    result_names = {result.check_name for result in results}
    expected_names = set(config.check_weights)
    if expected_names - result_names == {"drift"}:
        results = [
            *results,
            CheckResult(
                check_name="drift",
                status="PASS",
                severity="INFO",
                expected="reference dataset",
                observed="not supplied",
                affected_columns=[],
                message="Drift comparison skipped because no reference dataset was supplied.",
            ),
        ]
    result_names = {result.check_name for result in results}
    if result_names != expected_names:
        missing = sorted(expected_names - result_names)
        unexpected = sorted(result_names - expected_names)
        raise ValueError(f"check/config mismatch; missing={missing}, unexpected={unexpected}")

    total = 0.0
    reasons: list[str] = []
    critical_failure = False
    for result in results:
        weight = config.check_weights[result.check_name]
        credit = (
            1.0
            if result.status == "PASS"
            else config.warning_credit
            if result.status == "WARN"
            else 0.0
        )
        points = weight * credit
        total += points
        reasons.append(
            f"{result.check_name}: {result.status}, {points:.2f}/{weight:.2f} points - "
            f"{result.message}"
        )
        critical_failure |= result.status == "FAIL" and result.severity == "CRITICAL"

    score = round(total, 2)
    if critical_failure or score < config.block_below:
        decision: Literal["PASS", "WARN", "BLOCK"] = "BLOCK"
    elif score < config.pass_minimum:
        decision = "WARN"
    else:
        decision = "PASS"
    return GateResult(decision=decision, score=score, reasons=reasons, run_id=str(uuid4()))
