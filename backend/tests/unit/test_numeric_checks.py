from app.quality.numeric_checks import NullCheck, RangeCheck


def test_null_and_range_checks_detect_fixture_defects(
    frame_loader, contract, quality_config
) -> None:
    normal = frame_loader("normal")
    missing = frame_loader("missing_values")
    invalid_ranges = frame_loader("invalid_ranges")

    assert NullCheck().run(normal, contract, quality_config).status == "PASS"
    missing_result = NullCheck().run(missing, contract, quality_config)
    assert missing_result.status == "FAIL"
    assert missing_result.severity == "CRITICAL"
    assert RangeCheck().run(normal, contract, quality_config).status == "PASS"
    range_result = RangeCheck().run(invalid_ranges, contract, quality_config)
    assert range_result.status == "FAIL"
    assert range_result.affected_columns == ["age"]
