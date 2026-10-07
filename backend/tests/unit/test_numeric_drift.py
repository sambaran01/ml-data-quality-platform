import numpy as np
import pytest
from app.drift.config import DriftConfig
from app.drift.numeric import compare_numeric


def test_ks_and_psi_are_stable_for_identical_samples() -> None:
    values = np.linspace(-2, 2, 100)

    result = compare_numeric(values, values.copy(), DriftConfig())

    assert result.status == "STABLE"
    assert result.psi == pytest.approx(0)
    assert result.ks_statistic == 0
    assert result.ks_pvalue == 1
    assert not result.drift_detected


def test_large_sample_significance_without_ks_effect_does_not_flag() -> None:
    reference = np.linspace(0, 1, 20_000)
    current = reference + 0.03

    result = compare_numeric(reference, current, DriftConfig(psi_warn=1, psi_drift=2))

    assert result.statistically_significant
    assert result.ks_statistic < 0.1
    assert not result.effect_size_significant
    assert not result.drift_detected
    assert result.status == "STABLE"


def test_large_distribution_change_requires_significance_and_effect() -> None:
    reference = np.linspace(0, 1, 1000)
    current = reference + 0.4

    result = compare_numeric(reference, current, DriftConfig())

    assert result.statistically_significant
    assert result.effect_size_significant
    assert result.drift_detected
    assert result.status == "DRIFT"


def test_drift_thresholds_must_be_ordered() -> None:
    with pytest.raises(ValueError, match="psi_warn"):
        DriftConfig(psi_warn=0.4, psi_drift=0.2)
