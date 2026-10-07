"""Create a blocked run and wait for the separately running worker's incident."""

import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

BASE_URL = os.getenv("DATAGATE_API_URL", "http://127.0.0.1:8000").rstrip("/")


def request(
    path: str, body: bytes | None = None, content_type: str = "application/json"
) -> dict | list:
    request = Request(
        f"{BASE_URL}{path}",
        data=body,
        headers={"Content-Type": content_type} if body is not None else {},
        method="POST" if body is not None else "GET",
    )
    try:
        with urlopen(request, timeout=10) as response:
            return json.loads(response.read())
    except (HTTPError, URLError) as error:
        raise RuntimeError(f"API request {path} failed: {error}") from error


def main() -> int:
    suffix = uuid4().hex[:8]
    contract_name = f"incident_demo_{suffix}"
    dataset = request(
        "/datasets",
        json.dumps({"name": f"incident-demo-{suffix}"}).encode("utf-8"),
    )
    contract_source = (
        f"name: {contract_name}\nversion: 1\nmin_rows: 2\ncolumns:\n"
        "  id:\n    type: integer\n    nullable: false\n"
        "  value:\n    type: number\n    nullable: false\n    minimum: 0\n    maximum: 10\n"
    ).encode()
    request("/contracts", contract_source, "application/yaml")
    version = request(
        f"/datasets/{dataset['id']}/versions",
        b"id,value\n1,99\n2,3\n",
        "text/csv",
    )
    gate = request(
        "/pipeline/quality-gate",
        json.dumps({"dataset_version_id": version["id"], "contract_name": contract_name}).encode(
            "utf-8"
        ),
    )
    print(f"Gate run {gate['run_id']}: {gate['decision']} ({gate['score']:.2f}/100)")

    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        incidents = request("/incidents")
        match = next(
            (item for item in incidents if item["latest_quality_run_id"] == gate["run_id"]),
            None,
        )
        if match:
            print(
                f"Incident {match['id']}: {match['status']} {match['severity']} "
                f"({match['check_name']}, occurrence {match['occurrence_count']})"
            )
            return 0
        time.sleep(0.5)
    raise RuntimeError("worker did not create an incident within 30 seconds")


if __name__ == "__main__":
    raise SystemExit(main())
