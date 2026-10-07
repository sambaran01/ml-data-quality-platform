"""Categorical distribution comparison using Jensen-Shannon divergence."""

from collections import Counter
from collections.abc import Sequence
from typing import Any

import numpy as np
import pandas as pd
from pydantic import BaseModel

from app.drift.config import DriftConfig

_MISSING = object()
_EMPTY = object()


class CategoricalDriftResult(BaseModel):
    """A bounded categorical divergence and threshold-based status."""

    status: str
    divergence: float
    drift_detected: bool
    reference_count: int
    current_count: int


def _counts(values: Sequence[Any]) -> Counter:
    counts: Counter = Counter()
    for value in values:
        try:
            missing = bool(pd.isna(value))
        except (TypeError, ValueError):
            missing = False
        category = _MISSING if missing else value
        try:
            counts[category] += 1
        except TypeError as exc:
            raise ValueError("categorical values must be hashable scalars") from exc
    return counts


def jensen_shannon_divergence(reference: Sequence[Any], current: Sequence[Any]) -> float:
    """Return base-2 Jensen-Shannon divergence across the union of categories.

    Missing values form a category of their own; categories seen in only one
    sample receive zero probability in the other sample rather than being dropped.
    """
    ref_counts = _counts(reference)
    current_counts = _counts(current)
    if not ref_counts and not current_counts:
        return 0.0
    if not ref_counts:
        ref_counts[_EMPTY] = 1
    if not current_counts:
        current_counts[_EMPTY] = 1
    categories = dict.fromkeys((*ref_counts.keys(), *current_counts.keys()))
    ref_total = sum(ref_counts.values())
    current_total = sum(current_counts.values())
    ref_probabilities = np.array(
        [ref_counts.get(category, 0) / ref_total if ref_total else 0 for category in categories]
    )
    current_probabilities = np.array(
        [
            current_counts.get(category, 0) / current_total if current_total else 0
            for category in categories
        ]
    )
    midpoint = (ref_probabilities + current_probabilities) / 2

    def kl_divergence(probabilities: np.ndarray) -> float:
        positive = probabilities > 0
        return float(
            np.sum(probabilities[positive] * np.log2(probabilities[positive] / midpoint[positive]))
        )

    return float((kl_divergence(ref_probabilities) + kl_divergence(current_probabilities)) / 2)


def compare_categorical(
    reference: Sequence[Any], current: Sequence[Any], config: DriftConfig
) -> CategoricalDriftResult:
    """Classify a categorical divergence using configured warning/drift bands."""
    divergence = jensen_shannon_divergence(reference, current)
    detected = divergence >= config.jensen_shannon_drift
    status = (
        "DRIFT" if detected else "WARN" if divergence >= config.jensen_shannon_warn else "STABLE"
    )
    return CategoricalDriftResult(
        status=status,
        divergence=divergence,
        drift_detected=detected,
        reference_count=len(reference),
        current_count=len(current),
    )
