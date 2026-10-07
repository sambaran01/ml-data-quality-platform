"""Generate deterministic healthy and corrupted customer datasets for the demo."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

FIXTURE_NAMES = (
    "normal",
    "missing_values",
    "schema_changed",
    "invalid_ranges",
    "duplicates",
    "distribution_shift",
    "corrupted",
)


def make_fixtures(rows: int = 2000, seed: int = 2026) -> dict[str, pd.DataFrame]:
    """Build each defect from one reproducible healthy sample to simplify comparisons."""
    rng = np.random.default_rng(seed)
    age = rng.integers(18, 81, size=rows)
    income = rng.lognormal(mean=10.1, sigma=0.55, size=rows).round(2)
    country = rng.choice(["US", "UK", "IN"], size=rows, p=[0.45, 0.3, 0.25])
    logit = (age - 49) / 14 + (np.log1p(income) - np.log1p(25000)) * 0.9
    probability = 1 / (1 + np.exp(-logit))
    target = rng.binomial(1, probability)
    healthy = pd.DataFrame({"age": age, "income": income, "country": country, "target": target})
    healthy.loc[rng.choice(rows, size=max(1, round(rows * 0.02)), replace=False), "income"] = np.nan

    missing = healthy.copy()
    missing.loc[rng.choice(rows, size=round(rows * 0.46), replace=False), "income"] = np.nan

    schema_changed = healthy.rename(columns={"country": "region"}).copy()
    schema_changed["loyalty_tier"] = rng.choice(["silver", "gold"], size=rows)

    invalid_ranges = healthy.copy()
    invalid_count = max(1, round(rows * 0.05))
    invalid_indices = rng.choice(rows, size=invalid_count, replace=False)
    invalid_ranges.loc[invalid_indices, "age"] = rng.integers(100, 501, size=invalid_count)

    duplicate_count = max(1, round(rows * 0.04))
    duplicates = pd.concat(
        [healthy, healthy.sample(n=duplicate_count, random_state=seed)], ignore_index=True
    )

    shifted = healthy.copy()
    shifted["age"] = (shifted["age"] + 12).clip(18, 80)
    shifted["income"] = shifted["income"] * 1.8

    corrupted = healthy.copy()
    corrupted.loc[rng.choice(rows, size=round(rows * 0.46), replace=False), "income"] = np.nan
    bad_age = rng.choice(rows, size=round(rows * 0.55), replace=False)
    corrupted.loc[bad_age, "age"] = rng.integers(100, 501, size=len(bad_age))
    unknown_country = rng.choice(rows, size=round(rows * 0.8), replace=False)
    corrupted.loc[unknown_country, "country"] = "unknown"
    corrupted["income"] = corrupted["income"] * 2.5

    return {
        "normal": healthy,
        "missing_values": missing,
        "schema_changed": schema_changed,
        "invalid_ranges": invalid_ranges,
        "duplicates": duplicates,
        "distribution_shift": shifted,
        "corrupted": corrupted,
    }


def generate_fixtures(output_dir: Path, rows: int = 2000, seed: int = 2026) -> list[Path]:
    """Write deterministic CSV fixtures and return their paths."""
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, frame in make_fixtures(rows=rows, seed=seed).items():
        path = output_dir / f"{name}.csv"
        frame.to_csv(path, index=False, float_format="%.2f")
        paths.append(path)
    return paths


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parent / "fixtures",
        help="directory for generated CSV fixtures",
    )
    parser.add_argument("--rows", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()
    if args.rows < 100:
        parser.error("--rows must be at least 100 to satisfy the example contract")
    for path in generate_fixtures(args.output, rows=args.rows, seed=args.seed):
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
