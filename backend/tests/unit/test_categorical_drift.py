import math

import numpy as np
import pytest
from app.drift.categorical import compare_categorical, jensen_shannon_divergence
from app.drift.config import DriftConfig


def test_jensen_shannon_matches_hand_calculation() -> None:
    # Reference is [1/2, 1/2], current is [1, 0].
    reference_kl = 0.5 * math.log2(0.5 / 0.75) + 0.5 * math.log2(0.5 / 0.25)
    current_kl = math.log2(1 / 0.75)
    expected = 0.5 * reference_kl + 0.5 * current_kl

    assert jensen_shannon_divergence(["a", "b"], ["a", "a"]) == pytest.approx(expected)


def test_categorical_comparison_handles_unseen_and_missing_categories() -> None:
    result = compare_categorical(["a", "a", "b", None], ["a", "new", "new", np.nan], DriftConfig())

    assert result.divergence > 0.2
    assert result.drift_detected
    assert result.status == "DRIFT"


def test_identical_and_both_empty_distributions_are_stable() -> None:
    assert jensen_shannon_divergence(["a", None, "b"], ["a", np.nan, "b"]) == pytest.approx(0)
    assert jensen_shannon_divergence([], []) == 0


def test_one_empty_distribution_is_maximally_different() -> None:
    assert jensen_shannon_divergence([], ["a", "b"]) == pytest.approx(1)
