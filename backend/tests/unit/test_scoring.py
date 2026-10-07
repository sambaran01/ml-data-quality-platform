import pytest
from app.quality.engine import run_checks
from app.quality.scoring import score_results


def test_scoring_is_deterministic_and_explains_every_check(
    frame_loader, contract, quality_config
) -> None:
    normal = run_checks(frame_loader("normal"), contract, quality_config)
    corrupted = run_checks(frame_loader("corrupted"), contract, quality_config)

    healthy_gate = score_results(normal, quality_config)
    first_bad_gate = score_results(corrupted, quality_config)
    second_bad_gate = score_results(corrupted, quality_config)

    assert healthy_gate.score == 100
    assert healthy_gate.decision == "PASS"
    assert first_bad_gate.score == second_bad_gate.score == 40
    assert first_bad_gate.decision == "BLOCK"
    assert len(first_bad_gate.reasons) == len(quality_config.check_weights)
    assert all("points" in reason for reason in first_bad_gate.reasons)
    assert first_bad_gate.run_id != second_bad_gate.run_id


def test_scoring_rejects_a_mismatched_check_set(quality_config) -> None:
    with pytest.raises(ValueError, match="check/config mismatch"):
        score_results([], quality_config)
