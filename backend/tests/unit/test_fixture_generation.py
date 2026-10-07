from pathlib import Path

from datasets.generate import FIXTURE_NAMES, generate_fixtures

ROOT = Path(__file__).resolve().parents[3]


def test_fixture_generator_is_deterministic() -> None:
    temp_root = ROOT / "backend" / "tests" / ".pytest_tmp" / "determinism"
    first = temp_root / "first"
    second = temp_root / "second"

    first_paths = generate_fixtures(first, rows=300, seed=17)
    second_paths = generate_fixtures(second, rows=300, seed=17)

    assert [path.stem for path in first_paths] == list(FIXTURE_NAMES)
    first_bytes = [path.read_bytes() for path in first_paths]
    second_bytes = [path.read_bytes() for path in second_paths]
    assert first_bytes == second_bytes


def test_each_fixture_contains_its_documented_defect(frame_loader) -> None:
    normal = frame_loader("normal")
    missing = frame_loader("missing_values")
    schema = frame_loader("schema_changed")
    ranges = frame_loader("invalid_ranges")
    duplicates = frame_loader("duplicates")
    shifted = frame_loader("distribution_shift")
    corrupted = frame_loader("corrupted")

    assert 1 <= normal["income"].isna().mean() * 100 <= 3
    assert missing["income"].isna().mean() > 0.4
    assert "country" not in schema and "region" in schema
    assert ranges["age"].max() > 80
    assert duplicates.duplicated().any()
    assert shifted["income"].median() > normal["income"].median() * 1.5
    assert corrupted["income"].isna().mean() > 0.4
    assert (corrupted["age"] > 80).any()
    assert (corrupted["country"] == "unknown").mean() > 0.7
