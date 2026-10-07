from app.drift.engine import compare_frames


def test_drift_engine_is_stable_for_identical_frame(frame_loader, contract, drift_config) -> None:
    frame = frame_loader("normal")

    assessment = compare_frames(frame, frame.copy(), contract, drift_config)

    assert not assessment.drift_detected
    assert assessment.check_result.status == "PASS"
    assert len(assessment.details) == len(contract.columns)


def test_drift_engine_flags_distribution_shift_fixture(
    frame_loader, contract, drift_config
) -> None:
    assessment = compare_frames(
        frame_loader("normal"), frame_loader("distribution_shift"), contract, drift_config
    )

    assert assessment.drift_detected
    assert assessment.check_result.status == "WARN"
    assert {"age", "income"}.intersection(assessment.check_result.affected_columns)
