from hashlib import sha256
from uuid import uuid4


def _contract_source(name: str, description: str = "") -> str:
    return (
        f"name: {name}\nversion: 1\ncolumns:\n  value:\n    type: number\n"
        f"    nullable: false\n{description}"
    )


def test_contract_api_creates_hashes_and_reads_versions(api_client) -> None:
    name = f"api-contract-{uuid4()}"
    first_source = _contract_source(name)
    first = api_client.post(
        "/contracts", content=first_source, headers={"content-type": "application/yaml"}
    )
    assert first.status_code == 201
    assert first.json()["version"] == 1
    assert first.json()["content_hash"] == sha256(first_source.encode()).hexdigest()

    second_source = _contract_source(name, "# formatting is part of the source hash\n")
    second = api_client.post(
        "/contracts", content=second_source, headers={"content-type": "text/yaml"}
    )
    assert second.status_code == 201
    assert second.json()["version"] == 2
    assert second.json()["content_hash"] != first.json()["content_hash"]

    latest = api_client.get(f"/contracts/{name}")
    version_one = api_client.get(f"/contracts/{name}/versions/1")
    assert latest.json()["version"] == 2
    assert version_one.json()["content"] == first_source
    assert version_one.json()["spec"]["columns"]["value"]["type"] == "number"
    versions = api_client.get("/contracts").json()
    assert [item["version"] for item in versions if item["name"] == name] == [2, 1]


def test_contract_api_reports_invalid_yaml_and_missing_version(api_client) -> None:
    invalid = api_client.post(
        "/contracts", content="name: [broken", headers={"content-type": "application/yaml"}
    )
    assert invalid.status_code == 422
    assert "invalid YAML" in invalid.json()["detail"]
    assert api_client.get("/contracts/not-found").status_code == 404
    assert api_client.get("/contracts/not-found/versions/1").status_code == 404
