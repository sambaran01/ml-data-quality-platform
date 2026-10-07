# Drift Detection

Drift compares a current dataset version with a pinned baseline or the latest earlier version whose quality-gate decision was `PASS`. The pure comparison library receives two in-memory dataframes; the application service loads the bytes through `ObjectStorage`.

## Numeric Columns

PSI uses reference-derived quantile buckets:

`PSI = sum((current_pct - reference_pct) * ln(current_pct / reference_pct))`

Empty buckets receive a small epsilon. Configured bands default to `0.10` for warning and `0.25` for drift. PSI is an effect-size-style measure, not a significance test.

The two-sample KS test reports statistic `D` and p-value. A KS result flags drift only when both `p <= ks_alpha` and `D >= ks_min_effect_size`, defaulting to `0.05` and `0.10`. PSI at or above its drift threshold can independently flag a practically large shift. This conjunction avoids treating tiny, high-sample changes as incidents.

## Categorical Columns

Base-2 Jensen-Shannon divergence compares distributions over the union of categories, including explicit missing and unseen categories. Its range is `0` (same distribution) to `1` (disjoint distributions). Defaults warn at `0.10` and flag drift at `0.20`.

## Interpretation

Use PSI to monitor binned numeric movement, KS when sample-level significance and a CDF effect size are both useful, and Jensen-Shannon for categorical changes. These checks describe input distribution changes; they do not prove model quality has degraded. Drift contributes a configured 10 points to the quality score and appears in the same per-check explanation as the quality checks.
