from scripts.benchmark_quality import build_frame, load_benchmark_contract, markdown_table


def test_benchmark_generator_is_repeatable_and_valid():
    first = build_frame(500, seed=17)
    second = build_frame(500, seed=17)

    assert first.equals(second)
    assert list(first.columns) == ["age", "income", "country", "target"]
    assert load_benchmark_contract(500).max_rows == 500


def test_markdown_table_reports_all_required_measurements():
    table = markdown_table(
        [
            {
                "rows": 10_000,
                "latency_seconds": 0.25,
                "rows_per_second": 40_000,
                "peak_rss_mib": 88.5,
                "decision": "PASS",
                "check_count": 8,
                "slowest_check": "duplicates",
            }
        ]
    )

    assert "Latency (s)" in table
    assert "Rows/sec" in table
    assert "Peak RSS (MiB)" in table
    assert "10,000" in table
