"""Compare stable and shifted fixtures with the configured drift gate."""

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.extend([str(ROOT), str(ROOT / "backend")])

from app.drift.config import DriftConfig  # noqa: E402
from app.drift.engine import compare_frames  # noqa: E402
from app.quality.config import QualityConfig  # noqa: E402
from app.quality.contracts import parse_contract_yaml  # noqa: E402
from app.quality.engine import run_checks  # noqa: E402
from app.quality.scoring import score_results  # noqa: E402

from datasets.generate import make_fixtures  # noqa: E402


def assess(label: str, reference, current, contract, drift_config, quality_config) -> None:
    drift = compare_frames(reference, current, contract, drift_config)
    results = [*run_checks(current, contract, quality_config), drift.check_result]
    gate = score_results(results, quality_config)
    print(f"{label}: {gate.decision} ({gate.score:.2f}/100)")
    for detail in drift.details:
        if detail["kind"] == "numeric":
            print(
                f"  {detail['column']}: PSI={detail['psi']:.3f}, "
                f"KS D={detail['ks_statistic']:.3f}, p={detail['ks_pvalue']:.3g}, "
                f"status={detail['status']}"
            )
        else:
            print(
                f"  {detail['column']}: Jensen-Shannon={detail['divergence']:.3f}, "
                f"status={detail['status']}"
            )
    print(f"  {drift.check_result.message}")


def main() -> int:
    contract = parse_contract_yaml(
        (ROOT / "contracts" / "customer_data.yaml").read_text(encoding="utf-8")
    ).spec
    drift_config = DriftConfig.model_validate(
        yaml.safe_load((ROOT / "config" / "drift.yaml").read_text(encoding="utf-8"))
    )
    quality_config = QualityConfig.model_validate(
        yaml.safe_load((ROOT / "config" / "quality.yaml").read_text(encoding="utf-8"))
    )
    fixtures = make_fixtures()

    print("Drift gate demo (normal compared with itself, then with distribution_shift)")
    assess(
        "normal vs normal",
        fixtures["normal"],
        fixtures["normal"],
        contract,
        drift_config,
        quality_config,
    )
    assess(
        "normal vs distribution_shift",
        fixtures["normal"],
        fixtures["distribution_shift"],
        contract,
        drift_config,
        quality_config,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
