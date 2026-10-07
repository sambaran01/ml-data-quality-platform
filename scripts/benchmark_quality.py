"""Benchmark the in-memory quality checks on repeatable synthetic customer data."""

import argparse
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pandas as pd
import psutil
import yaml
from app.quality.config import QualityConfig
from app.quality.contracts import parse_contract_yaml
from app.quality.engine import DEFAULT_CHECKS, run_checks
from app.quality.scoring import score_results

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SIZES = (10_000, 100_000, 1_000_000)


def build_frame(rows: int, seed: int) -> pd.DataFrame:
    """Build the same valid four-column mix for each size without disk I/O."""
    rng = np.random.default_rng(seed)
    income = rng.uniform(20_000, 250_000, size=rows)
    return pd.DataFrame(
        {
            "age": rng.integers(18, 81, size=rows, dtype=np.int16),
            "income": income,
            "country": rng.choice(np.array(["US", "UK", "IN"], dtype=object), size=rows),
            "target": (income > 135_000).astype(np.int8),
        }
    )


def load_benchmark_contract(max_rows: int):
    """Use production check rules with a size-appropriate upper row limit."""
    source = f"""name: benchmark_customer_data
version: 1
min_rows: 100
max_rows: {max_rows}
allow_duplicates: false
columns:
  age:
    type: integer
    nullable: false
    minimum: 18
    maximum: 80
  income:
    type: number
    nullable: false
    minimum: 0
    maximum: 1000000
  country:
    type: string
    nullable: false
    allowed_values: [US, UK, IN]
  target:
    type: integer
    nullable: false
    allowed_values: [0, 1]
"""
    return parse_contract_yaml(source).spec


def run_one_size(rows: int, seed: int) -> dict[str, float | int | str]:
    """Measure the quality engine's latency and process RSS on one isolated input."""
    frame = build_frame(rows, seed)
    contract = load_benchmark_contract(rows)
    config = QualityConfig.model_validate(
        yaml.safe_load((ROOT / "config" / "quality.yaml").read_text(encoding="utf-8"))
    )
    process = psutil.Process()
    peak_rss = [process.memory_info().rss]
    stop = threading.Event()

    def sample_memory() -> None:
        while not stop.wait(0.005):
            peak_rss[0] = max(peak_rss[0], process.memory_info().rss)

    sampler = threading.Thread(target=sample_memory, daemon=True)
    sampler.start()
    started = time.perf_counter()
    try:
        results = run_checks(frame, contract, config)
        gate = score_results(results, config)
    finally:
        elapsed = time.perf_counter() - started
        stop.set()
        sampler.join()
        peak_rss[0] = max(peak_rss[0], process.memory_info().rss)
    check_durations = {}
    for check in DEFAULT_CHECKS:
        check_started = time.perf_counter()
        check.run(frame, contract, config)
        check_durations[check.check_name] = time.perf_counter() - check_started
    slowest_check = max(check_durations, key=check_durations.get)
    return {
        "rows": rows,
        "latency_seconds": elapsed,
        "rows_per_second": rows / elapsed,
        "peak_rss_mib": peak_rss[0] / (1024 * 1024),
        "decision": gate.decision,
        "check_count": len(results),
        "slowest_check": slowest_check,
    }


def markdown_table(results: list[dict[str, float | int | str]]) -> str:
    """Format benchmark results consistently for README and terminal output."""
    lines = [
        "| Rows | Latency (s) | Rows/sec | Peak RSS (MiB) | Decision | Slowest check* |",
        "|---:|---:|---:|---:|:---|:---|",
    ]
    for item in results:
        lines.append(
            f"| {item['rows']:,} | {item['latency_seconds']:.3f} | "
            f"{item['rows_per_second']:,.0f} | {item['peak_rss_mib']:.1f} | "
            f"{item['decision']} | {item['slowest_check']} |"
        )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", nargs="+", type=int, default=DEFAULT_SIZES)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--output", type=Path, help="write a Markdown table to this path")
    parser.add_argument("--single-size", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.single_size is not None:
        print(json.dumps(run_one_size(args.single_size, args.seed)))
        return 0

    results = []
    for rows in args.sizes:
        completed = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--single-size",
                str(rows),
                "--seed",
                str(args.seed),
            ],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        result = json.loads(completed.stdout)
        results.append(result)
        print(f"Completed {rows:,} rows: {result['latency_seconds']:.3f}s")

    table = markdown_table(results)
    print(f"\n{table}")
    if args.output:
        args.output.write_text(table + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
