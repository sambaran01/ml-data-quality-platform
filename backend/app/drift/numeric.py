"""Hand-implemented numeric distribution comparisons."""

import numpy as np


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
