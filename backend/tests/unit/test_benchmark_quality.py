from scripts.benchmark_quality import (
    build_frame,
    load_benchmark_contract,
    markdown_table,
    summarize_samples,
)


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
                "latency_seconds": {"median": 0.25, "min": 0.2, "max": 0.3},
                "rows_per_second": {"median": 40_000, "min": 30_000, "max": 50_000},
                "peak_rss_mib": {"median": 88.5, "min": 80, "max": 95},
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


def test_repeat_summary_keeps_raw_samples_and_per_check_statistics():
    result = summarize_samples(
        100,
        [
            {
                "rows": 100,
                "latency_seconds": 1.0,
                "peak_rss_mib": 50.0,
                "check_seconds": {"missingness": 0.2},
                "decision": "PASS",
                "check_count": 1,
            },
            {
                "rows": 100,
                "latency_seconds": 2.0,
                "peak_rss_mib": 60.0,
                "check_seconds": {"missingness": 0.4},
                "decision": "PASS",
                "check_count": 1,
            },
        ],
    )

    assert result["latency_seconds"] == {"median": 1.5, "min": 1.0, "max": 2.0}
    assert result["check_seconds"]["missingness"] == {
        "median": 0.30000000000000004,
        "min": 0.2,
        "max": 0.4,
    }
    assert len(result["samples"]) == 2
