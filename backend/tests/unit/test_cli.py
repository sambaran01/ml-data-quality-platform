from pathlib import Path

from app.cli import main

ROOT = Path(__file__).resolve().parents[3]
CONTRACT = ROOT / "contracts" / "customer_data.yaml"


def test_cli_reports_pass_for_healthy_fixture(frame_loader, generated_fixtures, capsys) -> None:
    exit_code = main(
        ["check", "--data", str(generated_fixtures["normal"]), "--contract", str(CONTRACT)]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Decision: PASS" in output
    assert "schema: PASS" in output


def test_cli_blocks_corrupted_data_with_clear_report(generated_fixtures, capsys) -> None:
    exit_code = main(
        ["check", "--data", str(generated_fixtures["corrupted"]), "--contract", str(CONTRACT)]
    )

    output = capsys.readouterr().out
    assert exit_code != 0
    assert "Decision: BLOCK" in output
    assert "missingness: FAIL" in output
    assert "Traceback" not in output
