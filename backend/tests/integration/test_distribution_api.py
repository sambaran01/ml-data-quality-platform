from uuid import uuid4


def upload(api_client, dataset_id: str, csv: bytes) -> dict:
    response = api_client.post(
        f"/datasets/{dataset_id}/versions",
        content=csv,
        headers={"content-type": "text/csv"},
    )
    assert response.status_code == 201
    return response.json()


def test_distribution_endpoint_compares_numeric_and_category_samples(api_client) -> None:
    dataset = api_client.post("/datasets", json={"name": f"distribution-{uuid4()}"}).json()
    first = upload(
        dataset_id=dataset["id"], api_client=api_client, csv=b"amount,kind\n1,A\n2,B\n3,A\n"
    )
    second = upload(
        dataset_id=dataset["id"], api_client=api_client, csv=b"amount,kind\n5,B\n6,C\n7,C\n"
    )

    numeric = api_client.get(
        f"/datasets/{dataset['id']}/distribution",
        params={"column": "amount", "current_version_id": second["id"]},
    )
    assert numeric.status_code == 200
    numeric_result = numeric.json()
    assert numeric_result["kind"] == "numeric"
    assert numeric_result["reference_version_id"] == first["id"]
    assert numeric_result["current_version_id"] == second["id"]
    assert sum(bucket["reference_count"] for bucket in numeric_result["bins"]) == 3
    assert sum(bucket["current_count"] for bucket in numeric_result["bins"]) == 3

    category = api_client.get(
        f"/datasets/{dataset['id']}/distribution",
        params={"column": "kind"},
    )
    assert category.status_code == 200
    category_result = category.json()
    assert category_result["kind"] == "categorical"
    assert {bucket["label"] for bucket in category_result["bins"]} == {"A", "B", "C"}
    assert sum(bucket["reference_count"] for bucket in category_result["bins"]) == 3
    assert sum(bucket["current_count"] for bucket in category_result["bins"]) == 3


def test_distribution_endpoint_limits_bin_count_and_reports_missing_columns(api_client) -> None:
    dataset = api_client.post("/datasets", json={"name": f"distribution-limit-{uuid4()}"}).json()
    upload(api_client=api_client, dataset_id=dataset["id"], csv=b"score\n1\n2\n3\n")
    too_many = api_client.get(
        f"/datasets/{dataset['id']}/distribution", params={"column": "score", "bins": 33}
    )
    assert too_many.status_code == 422
    missing = api_client.get(f"/datasets/{dataset['id']}/distribution", params={"column": "absent"})
    assert missing.status_code == 404


def test_distribution_endpoint_caps_rows_and_bins_numeric_data(api_client) -> None:
    dataset = api_client.post("/datasets", json={"name": f"distribution-cap-{uuid4()}"}).json()
    csv = ("score\n" + "\n".join(str(index % 100) for index in range(10_005))).encode()
    upload(api_client=api_client, dataset_id=dataset["id"], csv=csv)
    response = api_client.get(
        f"/datasets/{dataset['id']}/distribution", params={"column": "score", "bins": 8}
    )
    assert response.status_code == 200
    result = response.json()
    assert result["truncated"] is True
    assert result["current_sample_count"] == 10_000
    assert len(result["bins"]) == 8
    assert sum(item["current_count"] for item in result["bins"]) == 10_000
