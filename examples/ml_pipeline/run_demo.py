"""Compare a healthy sklearn model with training on corrupted data behind the gate."""

from pathlib import Path

import pandas as pd
import yaml
from app.quality.config import QualityConfig
from app.quality.contracts import parse_contract_yaml
from app.quality.engine import run_checks
from app.quality.scoring import score_results
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
FEATURES = ["age", "income"]


def train_model(training_data: pd.DataFrame):
    model = make_pipeline(
        SimpleImputer(strategy="median"),
        StandardScaler(),
        LogisticRegression(max_iter=1000, random_state=17),
    )
    model.fit(training_data[FEATURES], training_data["target"])
    return model


def main() -> int:
    fixture_dir = ROOT / "datasets" / "fixtures"
    healthy = pd.read_csv(fixture_dir / "normal.csv")
    corrupted = pd.read_csv(fixture_dir / "corrupted.csv")
    healthy_train, healthy_test = train_test_split(
        healthy, test_size=0.3, random_state=17, stratify=healthy["target"]
    )
    corrupted_train, _ = train_test_split(
        corrupted, test_size=0.3, random_state=17, stratify=corrupted["target"]
    )

    healthy_model = train_model(healthy_train)
    healthy_score = accuracy_score(
        healthy_test["target"], healthy_model.predict(healthy_test[FEATURES])
    )
    shifted_score = accuracy_score(corrupted["target"], healthy_model.predict(corrupted[FEATURES]))
    unguarded_model = train_model(corrupted_train)
    corrupted_score = accuracy_score(
        healthy_test["target"], unguarded_model.predict(healthy_test[FEATURES])
    )
    print(f"Healthy training data -> clean holdout accuracy: {healthy_score:.3f}")
    print(f"Healthy trained model -> corrupted data accuracy: {shifted_score:.3f}")
    print(f"Corrupted training data -> clean holdout accuracy: {corrupted_score:.3f}")

    contract_text = (ROOT / "contracts" / "customer_data.yaml").read_text(encoding="utf-8")
    config_text = (ROOT / "config" / "quality.yaml").read_text(encoding="utf-8")
    contract = parse_contract_yaml(contract_text).spec
    config = QualityConfig.model_validate(yaml.safe_load(config_text))
    gate = score_results(run_checks(corrupted, contract, config), config)
    print(f"Gate decision for corrupted data: {gate.decision} ({gate.score:.2f}/100)")

    if gate.decision == "BLOCK":
        print("Corrupted training stopped before the gated model fit.")
        return 0
    train_model(corrupted_train)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
