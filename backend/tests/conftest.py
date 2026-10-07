from pathlib import Path

import pandas as pd
import pytest
import yaml
from app.drift.config import DriftConfig
from app.quality.config import QualityConfig
from app.quality.contracts import ContractSpec, parse_contract_yaml

from datasets.generate import generate_fixtures

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_DIR = ROOT / "backend" / "tests" / ".pytest_tmp" / "shared-fixtures"


@pytest.fixture(scope="session")
def generated_fixtures() -> dict[str, Path]:
    return {path.stem: path for path in generate_fixtures(FIXTURE_DIR)}


@pytest.fixture
def frame_loader(generated_fixtures: dict[str, Path]):
    def load(name: str) -> pd.DataFrame:
        return pd.read_csv(generated_fixtures[name])

    return load


@pytest.fixture
def contract() -> ContractSpec:
    source = (ROOT / "contracts" / "customer_data.yaml").read_text(encoding="utf-8")
    return parse_contract_yaml(source).spec


@pytest.fixture
def quality_config() -> QualityConfig:
    source = (ROOT / "config" / "quality.yaml").read_text(encoding="utf-8")
    return QualityConfig.model_validate(yaml.safe_load(source))


@pytest.fixture
def drift_config() -> DriftConfig:
    source = (ROOT / "config" / "drift.yaml").read_text(encoding="utf-8")
    return DriftConfig.model_validate(yaml.safe_load(source))
