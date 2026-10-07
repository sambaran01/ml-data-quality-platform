"""Shared quality check result types and schema validation."""

from typing import Any, Literal, Protocol

import pandas as pd
from pydantic import BaseModel

from app.quality.config import QualityConfig
from app.quality.contracts import ContractSpec

CheckStatus = Literal["PASS", "WARN", "FAIL"]
Severity = Literal["INFO", "WARN", "CRITICAL"]


class CheckResult(BaseModel):
    check_name: str
    status: CheckStatus
    severity: Severity
    expected: Any
    observed: Any
    affected_columns: list[str]
    message: str


class QualityCheck(Protocol):
    """One named, deterministic quality check over an in-memory dataframe."""

    check_name: str

    def run(
        self, data: pd.DataFrame, contract: ContractSpec, config: QualityConfig
    ) -> CheckResult: ...


def result(
    name: str,
    status: CheckStatus,
    expected: Any,
    observed: Any,
    columns: list[str],
    message: str,
    severity: Severity | None = None,
) -> CheckResult:
    """Build a consistent structured outcome for one check."""
    chosen_severity = severity or ("INFO" if status == "PASS" else "WARN")
    return CheckResult(
        check_name=name,
        status=status,
        severity=chosen_severity,
        expected=expected,
        observed=observed,
        affected_columns=columns,
        message=message,
    )


class SchemaCheck:
    check_name = "schema"

    def run(self, data: pd.DataFrame, contract: ContractSpec, config: QualityConfig) -> CheckResult:
        expected = set(contract.columns)
        observed = set(map(str, data.columns))
        missing = sorted(expected - observed)
        unexpected = sorted(observed - expected)
        issues = missing + unexpected
        status: CheckStatus = "FAIL" if issues else "PASS"
        return result(
            self.check_name,
            status,
            sorted(expected),
            sorted(observed),
            issues,
            f"Missing columns: {missing}; unexpected columns: {unexpected}"
            if issues
            else "Schema matches.",
            "CRITICAL" if config.is_critical(self.check_name, len(issues)) else None,
        )


class TypeCheck:
    check_name = "type"

    def run(self, data: pd.DataFrame, contract: ContractSpec, config: QualityConfig) -> CheckResult:
        errors: dict[str, str] = {}
        for name, rule in contract.columns.items():
            if name not in data:
                continue
            column = data[name].dropna()
            dtype = data[name].dtype
            if rule.type in {"integer", "number"}:
                valid = pd.api.types.is_numeric_dtype(dtype) and not pd.api.types.is_bool_dtype(
                    dtype
                )
                if valid and rule.type == "integer":
                    valid = bool((column.astype(float) % 1 == 0).all())
            elif rule.type == "boolean":
                valid = (
                    pd.api.types.is_bool_dtype(dtype)
                    or column.map(lambda value: isinstance(value, bool)).all()
                )
            else:
                valid = column.map(lambda value: isinstance(value, str)).all()
            if not valid:
                errors[name] = f"expected {rule.type}, got {dtype}"
        status: CheckStatus = "FAIL" if errors else "PASS"
        return result(
            self.check_name,
            status,
            {name: rule.type for name, rule in contract.columns.items()},
            errors or "all declared column types match",
            sorted(errors),
            f"Type mismatches: {errors}" if errors else "Column types match.",
            "CRITICAL" if config.is_critical(self.check_name, len(errors)) else None,
        )
