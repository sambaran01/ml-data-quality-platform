import math

import pytest
from app.drift.numeric import population_stability_index


def test_psi_matches_hand_calculation_with_explicit_reference_buckets() -> None:
    reference = [0, 0, 1, 1]
    current = [0, 0, 0, 1]

    score = population_stability_index(reference, current, bins=2, epsilon=1e-12)

    expected = 0.25 * math.log(1.5) + 0.25 * math.log(2)
    assert score == pytest.approx(expected, abs=1e-10)


def test_psi_is_zero_for_identical_and_finite_with_empty_buckets() -> None:
    same = population_stability_index([1, 2, 3, 4], [1, 2, 3, 4])
    empty_bucket = population_stability_index([0, 0, 1, 1], [0, 0, 0, 0])

    assert same == pytest.approx(0)
    assert math.isfinite(empty_bucket)
    assert empty_bucket > 0


def test_psi_handles_constant_reference_and_different_constant() -> None:
    same = population_stability_index([7, 7, 7], [7, 7, 7])
    shifted = population_stability_index([7, 7, 7], [8, 8, 8])

    assert same == pytest.approx(0)
    assert shifted > 1


@pytest.mark.parametrize(
    ("reference", "current", "message"),
    [([], [1], "finite value"), ([1], [], "finite value"), ([1], [1], "bins")],
)
def test_psi_rejects_empty_data_and_invalid_bins(reference, current, message) -> None:
    kwargs = {"bins": 0} if message == "bins" else {}
    with pytest.raises(ValueError, match=message):
        population_stability_index(reference, current, **kwargs)
