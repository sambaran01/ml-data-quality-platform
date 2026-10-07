from hashlib import sha256
from uuid import uuid4


def test_dataset_lifecycle_and_csv_versions(api_client, tmp_path) -> None:
    name = f"api-dataset-{uuid4()}"
    created = api_client.post("/datasets", json={"name": name, "description": "test"})
    assert created.status_code == 201
    dataset = created.json()
    dataset_id = dataset["id"]

    duplicate = api_client.post("/datasets", json={"name": name})
    assert duplicate.status_code == 409
    assert any(item["id"] == dataset_id for item in api_client.get("/datasets").json())

    csv_bytes = b"id,value\n1,alpha\n2,beta\n"
    uploaded = api_client.post(
        f"/datasets/{dataset_id}/versions",
        content=csv_bytes,
        headers={"content-type": "text/csv"},
    )
    assert uploaded.status_code == 201
    version = uploaded.json()
    assert version["version"] == 1
    assert version["row_count"] == 2
    digest = sha256(csv_bytes).hexdigest()
    assert version["content_hash"] == digest
    stored_object = tmp_path / "objects" / "datasets" / dataset_id / f"{digest}.csv"
    assert stored_object.read_bytes() == csv_bytes

    detail = api_client.get(f"/datasets/{dataset_id}")
    assert detail.status_code == 200
    assert len(detail.json()["versions"]) == 1
    assert api_client.delete(f"/datasets/{dataset_id}").status_code == 204
    assert api_client.get(f"/datasets/{dataset_id}").status_code == 404
    assert not stored_object.exists()


def test_dataset_upload_rejects_missing_dataset_and_invalid_csv(api_client) -> None:
    created = api_client.post("/datasets", json={"name": f"bad-csv-{uuid4()}"})
    dataset_id = created.json()["id"]
    missing = api_client.post(
        f"/datasets/{uuid4()}/versions",
        content=b"id,value\n1,a\n",
        headers={"content-type": "text/csv"},
    )
    assert missing.status_code == 404
    unsupported = api_client.post(
        f"/datasets/{uuid4()}/versions",
        content=b"id,value\n1,a\n",
        headers={"content-type": "application/json"},
    )
    assert unsupported.status_code == 415
    invalid_csv = api_client.post(
        f"/datasets/{dataset_id}/versions",
        content=b"\xff\xfe",
        headers={"content-type": "text/csv"},
    )
    assert invalid_csv.status_code == 422
