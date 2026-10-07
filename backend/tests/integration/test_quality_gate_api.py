from uuid import uuid4


def test_quality_gate_reads_storage_and_persists_queryable_results(api_client) -> None:
    name = f"gate-dataset-{uuid4()}"
    dataset = api_client.post("/datasets", json={"name": name}).json()
    contract_name = f"gate-contract-{uuid4()}"
    contract_source = (
        f"name: {contract_name}\nversion: 1\nmin_rows: 2\ncolumns:\n"
        "  id:\n    type: integer\n    nullable: false\n"
        "  value:\n    type: number\n    nullable: false\n    minimum: 0\n"
    )
    contract = api_client.post(
        "/contracts", content=contract_source, headers={"content-type": "application/yaml"}
    ).json()
    clean_upload = api_client.post(
        f"/datasets/{dataset['id']}/versions",
        content=b"id,value\n1,2.5\n2,3.5\n",
        headers={"content-type": "text/csv"},
    )
    clean_version = clean_upload.json()

    clean_gate = api_client.post(
        "/pipeline/quality-gate",
        json={"dataset_version_id": clean_version["id"], "contract_name": contract_name},
    )
    assert clean_gate.status_code == 200
    gate_result = clean_gate.json()
    assert gate_result["decision"] == "PASS"
    assert gate_result["score"] == 100

    stored = api_client.get(f"/quality-runs/{gate_result['run_id']}")
    assert stored.status_code == 200
    stored_run = stored.json()
    assert stored_run["dataset_version_id"] == clean_version["id"]
    assert stored_run["contract_id"] == contract["id"]
    assert len(stored_run["check_results"]) == 9
    assert (
        next(item for item in stored_run["check_results"] if item["check_name"] == "drift")[
            "status"
        ]
        == "PASS"
    )
    assert stored_run["check_results"][0]["possible_points"] == "5.00"
    assert api_client.get("/quality-runs").json()[0]["id"] == gate_result["run_id"]

    bad_upload = api_client.post(
        f"/datasets/{dataset['id']}/versions",
        content=b"id,value\n1,-1\n2,3\n",
        headers={"content-type": "text/csv"},
    )
    blocked_gate = api_client.post(
        "/pipeline/quality-gate",
        json={"dataset_version_id": bad_upload.json()["id"], "contract_name": contract_name},
    )
    assert blocked_gate.status_code == 200
    assert blocked_gate.json()["decision"] == "BLOCK"
    blocked_run = api_client.get(f"/quality-runs/{blocked_gate.json()['run_id']}").json()
    assert (
        next(item for item in blocked_run["check_results"] if item["check_name"] == "range")[
            "status"
        ]
        == "FAIL"
    )
    drift_runs = [item for item in blocked_run["check_results"] if item["check_name"] == "drift"]
    assert len(drift_runs) == 1
    assert "Distribution change" in drift_runs[0]["message"]
    assert api_client.delete(f"/datasets/{dataset['id']}").status_code == 409


def test_quality_gate_rejects_missing_inputs(api_client) -> None:
    response = api_client.post(
        "/pipeline/quality-gate",
        json={"dataset_version_id": str(uuid4()), "contract_name": "missing-contract"},
    )
    assert response.status_code == 404
    assert api_client.get(f"/quality-runs/{uuid4()}").status_code == 404
