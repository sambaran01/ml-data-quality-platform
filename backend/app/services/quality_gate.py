"""Load stored dataset bytes, run the pure quality engine, and prepare records."""

from decimal import Decimal
from io import BytesIO
from pathlib import Path

import pandas as pd
import yaml

from app.adapters.storage import ObjectStorage
from app.drift.config import DriftConfig
from app.drift.engine import DriftAssessment, compare_frames, skipped_drift_check
from app.models import CheckResultRecord
from app.quality.checks import CheckResult
from app.quality.config import QualityConfig
from app.quality.contracts import ContractSpec, parse_contract_yaml
from app.quality.engine import run_checks
from app.quality.scoring import GateResult, score_results

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def load_quality_config() -> QualityConfig:
    """Read scoring thresholds from the project config rather than hardcoding them."""
    source = (PROJECT_ROOT / "config" / "quality.yaml").read_text(encoding="utf-8")
    return QualityConfig.model_validate(yaml.safe_load(source))


def load_drift_config() -> DriftConfig:
    """Load statistical and practical drift thresholds from project config."""
    source = (PROJECT_ROOT / "config" / "drift.yaml").read_text(encoding="utf-8")
    return DriftConfig.model_validate(yaml.safe_load(source))


def evaluate_stored_dataset(
    storage: ObjectStorage,
    storage_key: str,
    contract_source: str,
    config: QualityConfig,
    drift_config: DriftConfig,
    reference_storage_key: str | None = None,
) -> tuple[GateResult, list[CheckResult], DriftAssessment | None]:
    """Evaluate an object-storage dataset without exposing local paths to quality code."""
    content = storage.get(storage_key)
    frame = pd.read_csv(BytesIO(content))
    contract: ContractSpec = parse_contract_yaml(contract_source).spec
    results = run_checks(frame, contract, config)
    assessment = None
    if reference_storage_key is not None:
        reference = pd.read_csv(BytesIO(storage.get(reference_storage_key)))
        assessment = compare_frames(reference, frame, contract, drift_config)
        results.append(assessment.check_result)
    else:
        results.append(skipped_drift_check())
    return score_results(results, config), results, assessment


def persistable_check_results(
    results: list[CheckResult], config: QualityConfig
) -> list[CheckResultRecord]:
    """Attach transparent per-check weighted points to the persisted evidence."""
    records = []
    for result in results:
        possible = config.check_weights[result.check_name]
        credit = (
            1.0
            if result.status == "PASS"
            else config.warning_credit
            if result.status == "WARN"
            else 0.0
        )
        records.append(
            CheckResultRecord(
                check_name=result.check_name,
                status=result.status,
                severity=result.severity,
                expected=result.expected,
                observed=result.observed,
                affected_columns=result.affected_columns,
                message=result.message,
                awarded_points=Decimal(str(round(possible * credit, 2))),
                possible_points=Decimal(str(possible)),
            )
        )
    return records
