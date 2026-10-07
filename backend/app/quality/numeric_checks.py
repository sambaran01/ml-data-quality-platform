"""Missingness and numeric bounds checks."""

import pandas as pd

from app.quality.checks import CheckResult, CheckStatus, Severity, result
from app.quality.config import QualityConfig
from app.quality.contracts import ContractSpec


class NullCheck:
    check_name = "missingness"

    def run(self, data: pd.DataFrame, contract: ContractSpec, config: QualityConfig) -> CheckResult:
        observed: dict[str, float] = {}
        violations: list[str] = []
        critical = False
        rows = len(data)
        for name, rule in contract.columns.items():
            if name not in data:
                continue
            missing_pct = float(data[name].isna().mean() * 100) if rows else 0.0
            observed[name] = round(missing_pct, 4)
            if (not rule.nullable and missing_pct > 0) or (
                rule.max_missing_pct is not None and missing_pct > rule.max_missing_pct
            ):
                violations.append(name)
                if missing_pct >= config.critical_missing_pct:
                    critical = True
        status: CheckStatus = "FAIL" if violations else "PASS"
        severity: Severity = "CRITICAL" if critical else ("WARN" if violations else "INFO")
        return result(
            self.check_name,
            status,
            {name: rule.max_missing_pct for name, rule in contract.columns.items()},
            observed,
            violations,
            f"Missingness exceeds contract limits in: {violations}"
            if violations
            else "Missingness is within limits.",
            severity,
        )


class RangeCheck:
    check_name = "range"

    def run(self, data: pd.DataFrame, contract: ContractSpec, config: QualityConfig) -> CheckResult:
        observed: dict[str, dict[str, float | int]] = {}
        violations: list[str] = []
        for name, rule in contract.columns.items():
            if name not in data or (rule.minimum is None and rule.maximum is None):
                continue
            values = pd.to_numeric(data[name], errors="coerce")
            below = int((values < rule.minimum).sum()) if rule.minimum is not None else 0
            above = int((values > rule.maximum).sum()) if rule.maximum is not None else 0
            observed[name] = {"below_minimum": below, "above_maximum": above}
            if below or above:
                violations.append(name)
        status: CheckStatus = "FAIL" if violations else "PASS"
        return result(
            self.check_name,
            status,
            {name: [rule.minimum, rule.maximum] for name, rule in contract.columns.items()},
            observed,
            violations,
            f"Values outside contract bounds in: {violations}"
            if violations
            else "Values are within bounds.",
            "CRITICAL"
            if config.is_critical(
                self.check_name,
                sum(sum(counts.values()) for counts in observed.values()),
            )
            else None,
        )
