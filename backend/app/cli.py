"""Command-line entry point for local quality checks."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

import pandas as pd
import yaml

from app.quality.config import QualityConfig
from app.quality.contracts import parse_contract_yaml
from app.quality.engine import run_checks
from app.quality.scoring import score_results


def _default_config_path() -> Path:
    return Path(__file__).resolve().parents[2] / "config" / "quality.yaml"


def _check(args: argparse.Namespace) -> int:
    try:
        contract_text = args.contract.read_text(encoding="utf-8")
        loaded_contract = parse_contract_yaml(contract_text)
        config_data = yaml.safe_load(args.config.read_text(encoding="utf-8"))
        config = QualityConfig.model_validate(config_data)
        data = pd.read_csv(args.data)
        results = run_checks(data, loaded_contract.spec, config)
        gate = score_results(results, config)
    except (OSError, ValueError, yaml.YAMLError, pd.errors.ParserError) as error:
        print(f"dq: {error}", file=sys.stderr)
        return 2

    print(f"Decision: {gate.decision} | score: {gate.score:.2f}/100 | run: {gate.run_id}")
    print(
        f"Contract: {loaded_contract.spec.name} v{loaded_contract.spec.version} "
        f"({loaded_contract.sha256})"
    )
    for reason in gate.reasons:
        print(f"- {reason}")
    return 2 if gate.decision == "BLOCK" else 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="dq", description="Check dataset quality against a YAML contract."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="evaluate one CSV dataset")
    check.add_argument("--data", type=Path, required=True)
    check.add_argument("--contract", type=Path, required=True)
    check.add_argument("--config", type=Path, default=_default_config_path())
    args = parser.parse_args(argv)
    if args.command == "check":
        return _check(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
