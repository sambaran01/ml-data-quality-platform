"""Categorical and dataset-level quality checks."""

import re

import pandas as pd

from app.quality.checks import CheckResult, CheckStatus, result
from app.quality.config import QualityConfig
from app.quality.contracts import ContractSpec


class CategoricalCheck:
    check_name = "categorical"

    def run(self, data: pd.DataFrame, contract: ContractSpec, config: QualityConfig) -> CheckResult:
        observed: dict[str, dict[str, int]] = {}
        violations: list[str] = []
        for name, rule in contract.columns.items():
            if name not in data or (rule.allowed_values is None and rule.regex is None):
                continue
            values = data[name].dropna()
            invalid = pd.Series(False, index=values.index)
            if rule.allowed_values is not None:
                invalid |= ~values.isin(rule.allowed_values)
            if rule.regex is not None:
                invalid |= ~values.astype(str).str.fullmatch(re.compile(rule.regex))
            count = int(invalid.sum())
            observed[name] = {"invalid_count": count, "checked_count": int(len(values))}
            if count:
                violations.append(name)
        invalid_count = sum(value["invalid_count"] for value in observed.values())
        checked_count = sum(value["checked_count"] for value in observed.values())
        invalid_pct = invalid_count / checked_count * 100 if checked_count else 0.0
        status: CheckStatus = (
            "WARN" if violations and invalid_pct > config.categorical_warn_pct else "PASS"
        )
        return result(
            self.check_name,
            status,
            {name: rule.allowed_values for name, rule in contract.columns.items()},
            observed,
            violations,
            f"Unexpected categorical values in: {violations}"
            if status == "WARN"
            else "Categorical values match or remain below the warning threshold.",
        )


class DuplicateCheck:
    check_name = "duplicates"

    def run(self, data: pd.DataFrame, contract: ContractSpec, config: QualityConfig) -> CheckResult:
        complete_rows = data.dropna()
        duplicate_rows = int(complete_rows.duplicated().sum())
        incomplete_rows = int(data.isna().any(axis=1).sum())
        failing = duplicate_rows > 0 and not contract.allow_duplicates
        status: CheckStatus = "FAIL" if failing else "PASS"
        return result(
            self.check_name,
            status,
            "no duplicate rows" if not contract.allow_duplicates else "duplicates allowed",
            {
                "duplicate_complete_rows": duplicate_rows,
                "incomplete_rows_excluded": incomplete_rows,
            },
            list(map(str, data.columns)) if failing else [],
            f"Found {duplicate_rows} duplicate rows."
            if failing
            else (
                "No disallowed complete-row duplicates; "
                f"excluded {incomplete_rows} incomplete rows."
            ),
            "CRITICAL" if failing and config.is_critical(self.check_name, duplicate_rows) else None,
        )


class UniquenessCheck:
    check_name = "uniqueness"

    def run(self, data: pd.DataFrame, contract: ContractSpec, config: QualityConfig) -> CheckResult:
        duplicates: dict[str, int] = {}
        for name, rule in contract.columns.items():
            if rule.unique and name in data:
                count = int(data[name].dropna().duplicated().sum())
                if count:
                    duplicates[name] = count
        status: CheckStatus = "FAIL" if duplicates else "PASS"
        return result(
            self.check_name,
            status,
            "declared unique columns have no repeated values",
            duplicates or "no duplicate values in unique columns",
            sorted(duplicates),
            f"Non-unique values found: {duplicates}"
            if duplicates
            else "Unique columns contain no repeated values.",
            "CRITICAL" if config.is_critical(self.check_name, sum(duplicates.values())) else None,
        )


class RowCountCheck:
    check_name = "row_count"

    def run(self, data: pd.DataFrame, contract: ContractSpec, config: QualityConfig) -> CheckResult:
        rows = len(data)
        failing = (contract.min_rows is not None and rows < contract.min_rows) or (
            contract.max_rows is not None and rows > contract.max_rows
        )
        status: CheckStatus = "FAIL" if failing else "PASS"
        return result(
            self.check_name,
            status,
            {"minimum": contract.min_rows, "maximum": contract.max_rows},
            rows,
            [],
            f"Row count {rows} is outside contract limits." if failing else f"Row count is {rows}.",
            "CRITICAL" if failing and config.is_critical(self.check_name, 1) else None,
        )
