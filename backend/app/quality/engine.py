"""Run the configured checks over an in-memory dataframe."""

import pandas as pd

from app.quality.checks import CheckResult, QualityCheck, SchemaCheck, TypeCheck
from app.quality.config import QualityConfig
from app.quality.contracts import ContractSpec
from app.quality.dataset_checks import (
    CategoricalCheck,
    DuplicateCheck,
    RowCountCheck,
    UniquenessCheck,
)
from app.quality.numeric_checks import NullCheck, RangeCheck

DEFAULT_CHECKS: tuple[QualityCheck, ...] = (
    SchemaCheck(),
    TypeCheck(),
    NullCheck(),
    RangeCheck(),
    CategoricalCheck(),
    DuplicateCheck(),
    UniquenessCheck(),
    RowCountCheck(),
)


def run_checks(
    data: pd.DataFrame,
    contract: ContractSpec,
    config: QualityConfig,
    checks: tuple[QualityCheck, ...] = DEFAULT_CHECKS,
) -> list[CheckResult]:
    """Return all check results; callers decide how to load data and present the outcome."""
    return [check.run(data, contract, config) for check in checks]
