import hashlib
from pathlib import Path

import pytest
from app.quality.contracts import ContractError, parse_contract_yaml

ROOT = Path(__file__).resolve().parents[3]


def test_customer_contract_validates_and_hashes_exact_yaml() -> None:
    source = (ROOT / "contracts" / "customer_data.yaml").read_text(encoding="utf-8")

    loaded = parse_contract_yaml(source)

    assert loaded.spec.name == "customer_data"
    assert loaded.spec.columns["income"].max_missing_pct == 5
    assert loaded.sha256 == hashlib.sha256(source.encode("utf-8")).hexdigest()


@pytest.mark.parametrize(
    ("source", "message"),
    [
        ("name: [", "invalid YAML"),
        ("name: missing_version\ncolumns: {}\n", "version"),
        (
            "name: bad\nversion: 1\ncolumns:\n  amount:\n"
            "    type: number\n    minimum: 20\n    maximum: 10\n",
            "minimum must be less than or equal to maximum",
        ),
        (
            "name: bad\nversion: 1\ncolumns:\n  code:\n    type: string\n    regex: '['\n",
            "invalid regex",
        ),
    ],
)
def test_invalid_contracts_raise_actionable_errors(source: str, message: str) -> None:
    with pytest.raises(ContractError, match=message):
        parse_contract_yaml(source)
