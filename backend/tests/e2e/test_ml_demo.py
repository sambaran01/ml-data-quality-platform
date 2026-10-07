import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_demo_shows_degradation_and_gate_blocks_corrupted_training() -> None:
    result = subprocess.run(
        [sys.executable, "examples/ml_pipeline/run_demo.py"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    healthy = re.search(
        r"Healthy training data -> clean holdout accuracy: ([0-9.]+)", result.stdout
    )
    shifted = re.search(
        r"Healthy trained model -> corrupted data accuracy: ([0-9.]+)", result.stdout
    )
    corrupted = re.search(
        r"Corrupted training data -> clean holdout accuracy: ([0-9.]+)", result.stdout
    )
    assert result.returncode == 0, result.stderr
    assert healthy and shifted and corrupted
    assert float(shifted.group(1)) < float(healthy.group(1))
    assert float(corrupted.group(1)) < float(healthy.group(1))
    assert "Gate decision for corrupted data: BLOCK" in result.stdout
    assert "stopped before the gated model fit" in result.stdout
