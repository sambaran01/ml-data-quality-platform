"""Compare our combined drift decisions with an independent Evidently report."""

import pandas as pd
import pytest
from app.drift.config import DriftConfig
from app.drift.engine import compare_frames
from app.quality.contracts import parse_contract_yaml
from evidently import DataDefinition, Dataset, Report
from evidently.presets import DataDriftPreset


@pytest.mark.filterwarnings("ignore:divide by zero encountered:RuntimeWarning")
def test_strong_shift_drift_share_agrees_with_evidently_within_tolerance() -> None:
    reference = pd.DataFrame(
        {
            "amount": [float(value) for value in range(100)],
            "segment": ["a"] * 75 + ["b"] * 25,
        }
    )
    current = pd.DataFrame(
        {
            "amount": [float(value + 100) for value in range(100)],
            "segment": ["b"] * 25 + ["c"] * 75,
        }
    )
    contract = parse_contract_yaml(
        """name: crosscheck
version: 1
columns:
  amount:
    type: number
  segment:
    type: string
"""
    ).spec

    assessment = compare_frames(reference, current, contract, DriftConfig())
    local_share = sum(item["drift_detected"] for item in assessment.details) / len(
        assessment.details
    )

    schema = DataDefinition(numerical_columns=["amount"], categorical_columns=["segment"])
    report = Report([DataDriftPreset()]).run(
        Dataset.from_pandas(current, data_definition=schema),
        Dataset.from_pandas(reference, data_definition=schema),
    )
    evidently_share = report.dict()["metrics"][0]["value"]["share"]

    assert evidently_share == pytest.approx(1.0)
    assert local_share == pytest.approx(evidently_share, abs=0.25)
