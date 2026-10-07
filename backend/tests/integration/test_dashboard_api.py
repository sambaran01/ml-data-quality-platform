from uuid import uuid4


def test_dashboard_summary_and_score_trend_use_persisted_runs(api_client) -> None:
    dataset_name = f"dashboard-{uuid4()}"
    dataset = api_client.post("/datasets", json={"name": dataset_name}).json()
    contract_name = f"dashboard-contract-{uuid4()}"
    contract = (
        f"name: {contract_name}\nversion: 1\nmin_rows: 2\ncolumns:\n"
        "  id:\n    type: integer\n    nullable: false\n"
        "  value:\n    type: number\n    nullable: false\n"
    )
    assert (
        api_client.post(
            "/contracts", content=contract, headers={"content-type": "application/yaml"}
        ).status_code
        == 201
    )
    version = api_client.post(
        f"/datasets/{dataset['id']}/versions",
        content=b"id,value\n1,4.0\n2,5.0\n",
        headers={"content-type": "text/csv"},
    ).json()
    gate = api_client.post(
        "/pipeline/quality-gate",
        json={"dataset_version_id": version["id"], "contract_name": contract_name},
    ).json()

    summary = api_client.get("/dashboard/summary").json()
    assert summary["dataset_count"] == 1
    assert summary["quality_run_count"] == 1
    assert summary["blocked_run_count"] == 0
    assert summary["recent_runs"][0]["id"] == gate["run_id"]
    assert len(summary["recent_runs"][0]["check_results"]) > 0

    trend = api_client.get(f"/dashboard/score-trend?dataset_id={dataset['id']}").json()
    assert len(trend) == 1
    assert trend[0]["dataset_name"] == dataset_name
    assert trend[0]["version"] == 1
    assert trend[0]["decision"] == "PASS"

    next_version = api_client.post(
        f"/datasets/{dataset['id']}/versions",
        content=b"id,value\n1,4.1\n2,5.1\n",
        headers={"content-type": "text/csv"},
    ).json()
    api_client.post(
        "/pipeline/quality-gate",
        json={"dataset_version_id": next_version["id"], "contract_name": contract_name},
    )
    drift_runs = api_client.get(f"/datasets/{dataset['id']}/drift-runs")
    assert drift_runs.status_code == 200
    assert len(drift_runs.json()) == 1
    assert drift_runs.json()[0]["reference_version_id"] == version["id"]
    assert len(api_client.get(f"/quality-runs?dataset_id={dataset['id']}").json()) == 2


def test_dashboard_cors_allows_vite_origin(api_client) -> None:
    response = api_client.options(
        "/dashboard/summary",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_dashboard_config_reports_live_gate_thresholds(api_client) -> None:
    response = api_client.get("/dashboard/config")
    assert response.status_code == 200
    assert response.json() == {"pass_minimum": 98, "block_below": 60}


def test_dashboard_drift_config_reports_live_psi_thresholds(api_client) -> None:
    response = api_client.get("/dashboard/drift-config")
    assert response.status_code == 200
    assert response.json() == {"psi_warn": 0.1, "psi_drift": 0.25}
