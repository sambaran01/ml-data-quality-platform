"""Hand-implemented numeric distribution comparisons."""

import numpy as np
from pydantic import BaseModel
from scipy.stats import ks_2samp

from app.drift.config import DriftConfig


class NumericDriftResult(BaseModel):
    """Numeric drift evidence with significance and effect-size components."""

    status: str
    psi: float
    ks_statistic: float
    ks_pvalue: float
    statistically_significant: bool
    effect_size_significant: bool
    drift_detected: bool


def _finite_values(values: np.ndarray | list[float]) -> np.ndarray:
    data = np.asarray(values, dtype=float).ravel()
    return data[np.isfinite(data)]


def population_stability_index(
    reference: np.ndarray | list[float],
    current: np.ndarray | list[float],
    *,
    bins: int = 10,
    epsilon: float = 1e-6,
) -> float:
    """Calculate PSI from reference-derived bins and smoothed proportions.

    The reference quantiles define stable comparison buckets; smoothing keeps
    empty buckets finite, while a centered split detects movement from constants.
    """
    if bins < 1:
        raise ValueError("bins must be at least 1")
    if not 0 < epsilon < 1:
        raise ValueError("epsilon must be greater than 0 and less than 1")
    ref = _finite_values(reference)
    new = _finite_values(current)
    if ref.size == 0 or new.size == 0:
        raise ValueError("reference and current must each contain a finite value")

    if np.ptp(ref) == 0:
        constant = ref[0]
        lower = np.nextafter(constant, -np.inf)
        upper = np.nextafter(constant, np.inf)
        edges = np.array([-np.inf, lower, upper, np.inf])
    else:
        quantiles = np.quantile(ref, np.linspace(0, 1, bins + 1))
        internal_edges = np.unique(quantiles[1:-1])
        edges = np.concatenate(([-np.inf], internal_edges, [np.inf]))

    ref_counts = np.histogram(ref, bins=edges)[0].astype(float)
    new_counts = np.histogram(new, bins=edges)[0].astype(float)
    ref_pct = (ref_counts + epsilon) / (ref_counts.sum() + epsilon * len(ref_counts))
    new_pct = (new_counts + epsilon) / (new_counts.sum() + epsilon * len(new_counts))
    return float(np.sum((new_pct - ref_pct) * np.log(new_pct / ref_pct)))


def compare_numeric(
    reference: np.ndarray | list[float],
    current: np.ndarray | list[float],
    config: DriftConfig,
) -> NumericDriftResult:
    """Combine PSI effect size with KS significance and KS effect size."""
    ref = _finite_values(reference)
    new = _finite_values(current)
    if ref.size == 0 or new.size == 0:
        raise ValueError("reference and current must each contain a finite value")
    psi = population_stability_index(ref, new, bins=config.numeric_bins)
    ks = ks_2samp(ref, new)
    significant = bool(ks.pvalue <= config.ks_alpha)
    effect_large = bool(ks.statistic >= config.ks_min_effect_size)
    detected = bool(psi >= config.psi_drift or (significant and effect_large))
    status = "DRIFT" if detected else "WARN" if psi >= config.psi_warn else "STABLE"
    return NumericDriftResult(
        status=status,
        psi=psi,
        ks_statistic=float(ks.statistic),
        ks_pvalue=float(ks.pvalue),
        statistically_significant=significant,
        effect_size_significant=effect_large,
        drift_detected=detected,
    )
