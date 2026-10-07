from app.quality.checks import SchemaCheck, TypeCheck


def test_schema_and_type_checks(frame_loader, contract, quality_config) -> None:
    normal = frame_loader("normal")
    changed = frame_loader("schema_changed")
    wrong_type = normal.copy()
    wrong_type["age"] = wrong_type["age"].astype(str)

    assert SchemaCheck().run(normal, contract, quality_config).status == "PASS"
    assert SchemaCheck().run(changed, contract, quality_config).status == "FAIL"
    assert TypeCheck().run(normal, contract, quality_config).status == "PASS"
    assert TypeCheck().run(wrong_type, contract, quality_config).affected_columns == ["age"]
