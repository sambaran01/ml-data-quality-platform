"""Load the documented healthy, corrupted, and fixed dataset versions through the API."""

import json
import os
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
BASE_URL = os.getenv("DATAGATE_API_URL", "http://localhost:8000").rstrip("/")
TOKEN = ""
CONTRACT_TEMPLATE = """name: {contract_name}
version: 1
min_rows: 100
columns:
  age:
    type: integer
    nullable: false
    minimum: 18
    maximum: 80
  income:
    type: number
    max_missing_pct: 5
  country:
    type: string
    nullable: false
    allowed_values: [US, UK, IN]
  target:
    type: integer
    nullable: false
    allowed_values: [0, 1]
"""


def request(path: str, body: dict | bytes | None = None, content_type: str = "application/json"):
    """Send one API request and decode its JSON response with useful errors."""
    if isinstance(body, dict):
        payload = json.dumps(body).encode("utf-8")
    else:
        payload = body
    request_object = Request(
        f"{BASE_URL}{path}",
        data=payload,
        headers={
            **({"Content-Type": content_type} if payload is not None else {}),
            **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}),
        },
        method="POST" if payload is not None else "GET",
    )
    try:
        with urlopen(request_object, timeout=15) as response:
            return json.loads(response.read())
    except (HTTPError, URLError, TimeoutError) as error:
        raise RuntimeError(f"API request {path} failed: {error}") from error


def login() -> None:
    """Authenticate the configured demo operator before using protected writes."""
    global TOKEN
    username = os.getenv("DATAGATE_USERNAME")
    password = os.getenv("DATAGATE_PASSWORD")
    if not username or not password:
        raise RuntimeError("Set DATAGATE_USERNAME and DATAGATE_PASSWORD before seeding")
    response = request("/auth/login", {"username": username, "password": password})
    TOKEN = response["access_token"]


def main() -> int:
    login()
    suffix = uuid4().hex[:8]
    contract_name = f"customer_data_demo_{suffix}"
    dataset = request(
        "/datasets",
        {
            "name": f"customer-data-demo-{suffix}",
            "description": "Healthy, corrupted, then repaired demo data",
        },
    )
    contract = request(
        "/contracts",
        CONTRACT_TEMPLATE.format(contract_name=contract_name).encode("utf-8"),
        "application/yaml",
    )
    print(f"Dataset: {dataset['name']} ({dataset['id']})")
    print(f"Contract: {contract_name} v{contract['version']}")

    versions = []
    for label, fixture in (
        ("v1 healthy", "normal.csv"),
        ("v2 corrupted", "corrupted.csv"),
        ("v3 fixed", "normal.csv"),
    ):
        csv_body = (ROOT / "datasets" / "fixtures" / fixture).read_bytes()
        version = request(f"/datasets/{dataset['id']}/versions", csv_body, "text/csv")
        gate = request(
            "/pipeline/quality-gate",
            {"dataset_version_id": version["id"], "contract_name": contract_name},
        )
        versions.append((version, gate))
        print(
            f"{label}: dataset version {version['version']} · "
            f"{gate['decision']} · score {gate['score']:.1f} · run {gate['run_id']}"
        )

    failed_run_id = versions[1][1]["run_id"]
    deadline = time.monotonic() + 45
    matching = []
    while time.monotonic() < deadline:
        matching = [
            item
            for item in request("/incidents")
            if item["dataset_id"] == dataset["id"]
            and item["latest_quality_run_id"] == failed_run_id
        ]
        if matching:
            break
        time.sleep(0.5)
    if not matching:
        raise RuntimeError(
            "No incidents appeared for the corrupted version; is the worker running?"
        )

    active = [item for item in matching if item["status"] in {"OPEN", "ACKNOWLEDGED"}]
    for incident in active:
        request(
            f"/incidents/{incident['id']}/transitions",
            {
                "to_status": "RESOLVED",
                "actor": "demo-seeder",
                "reason": "v3 fixed data passed the gate",
            },
        )
    print(f"Incidents created: {len(matching)} · resolved from v3: {len(active)}")
    print(f"Open the UI at http://localhost:5173/datasets/{dataset['id']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
