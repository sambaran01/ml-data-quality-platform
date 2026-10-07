"""Run reproducible DataGate measurements and save raw samples as JSON."""

# ruff: noqa: E402

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import platform
import re
import socket
import statistics
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

import httpx
import numpy as np
import pandas as pd
import psutil
from scipy.stats import ks_2samp
from sqlalchemy import select, text
from sqlalchemy.orm import Session, sessionmaker

ROOT = Path(__file__).resolve().parents[1]
sys.path.extend([str(ROOT), str(ROOT / "backend")])
sys.path.insert(0, str(ROOT / "scripts"))

from app.drift.categorical import jensen_shannon_divergence  # noqa: E402
from app.drift.config import DriftConfig  # noqa: E402
from app.drift.engine import compare_frames  # noqa: E402
from app.drift.numeric import compare_numeric, population_stability_index  # noqa: E402
from app.models import (
    ContractRecord,
    DriftRunRecord,
    QualityRunRecord,
)  # noqa: E402
from app.quality.config import QualityConfig  # noqa: E402
from app.quality.contracts import parse_contract_yaml  # noqa: E402
from app.quality.engine import run_checks  # noqa: E402
from app.quality.scoring import score_results  # noqa: E402
from app.workers.processor import process_one  # noqa: E402
from benchmark_quality import build_frame, load_benchmark_contract

from datasets.generate import FIXTURE_NAMES, make_fixtures  # noqa: E402

SEED = 2026
DEFAULT_SIZES = (10_000, 100_000, 1_000_000)
JWT_SECRET = "benchmark-only-secret-value-never-use-in-production-2026"
RESULTS_PATH = ROOT / "docs" / "benchmarks" / "results.json"
TEMP_ROOT = ROOT / ".benchmarks-tmp"


def summarize(values: list[float]) -> dict[str, float]:
    return {
        "median": float(statistics.median(values)),
        "min": float(min(values)),
        "max": float(max(values)),
    }


def repeat_samples(function, repeats: int, warmups: int) -> list:
    for _ in range(warmups):
        function()
    return [function() for _ in range(repeats)]


def config_objects() -> tuple[QualityConfig, DriftConfig, object]:
    import yaml

    quality = QualityConfig.model_validate(
        yaml.safe_load((ROOT / "config" / "quality.yaml").read_text(encoding="utf-8"))
    )
    drift = DriftConfig.model_validate(
        yaml.safe_load((ROOT / "config" / "drift.yaml").read_text(encoding="utf-8"))
    )
    contract = parse_contract_yaml(
        (ROOT / "contracts" / "customer_data.yaml").read_text(encoding="utf-8")
    ).spec
    return quality, drift, contract


def measure_quality(rows: int, repeats: int, warmups: int) -> dict:
    command = [
        sys.executable,
        str(ROOT / "scripts" / "benchmark_quality.py"),
        "--single-size",
        str(rows),
        "--seed",
        str(SEED),
    ]

    def run_child() -> dict:
        result = subprocess.run(
            command,
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        return json.loads(result.stdout)

    raw = repeat_samples(run_child, repeats, warmups)
    check_names = raw[0]["check_seconds"].keys()
    return {
        "rows": rows,
        "columns": 4,
        "repetitions": repeats,
        "warmups_discarded": warmups,
        "latency_seconds": summarize([item["latency_seconds"] for item in raw]),
        "rows_per_second": summarize([item["rows_per_second"] for item in raw]),
        "peak_rss_mib": summarize([item["peak_rss_mib"] for item in raw]),
        "check_seconds": {
            name: summarize([item["check_seconds"][name] for item in raw]) for name in check_names
        },
        "slowest_check": max(
            check_names,
            key=lambda name: statistics.median([item["check_seconds"][name] for item in raw]),
        ),
        "decision": raw[-1]["decision"],
        "samples": raw,
    }


def measure_loading(rows: int, repeats: int, warmups: int) -> dict:
    TEMP_ROOT.mkdir(exist_ok=True)
    frame = build_frame(rows, SEED)
    csv_path = TEMP_ROOT / f"loading-{rows}.csv"
    parquet_path = TEMP_ROOT / f"loading-{rows}.parquet"
    frame.to_csv(csv_path, index=False)
    frame.to_parquet(parquet_path, index=False)

    def time_read(path: Path, reader) -> float:
        started = time.perf_counter()
        reader(path)
        return time.perf_counter() - started

    csv_samples = repeat_samples(lambda: time_read(csv_path, pd.read_csv), repeats, warmups)
    parquet_samples = repeat_samples(
        lambda: time_read(parquet_path, pd.read_parquet), repeats, warmups
    )
    return {
        "rows": rows,
        "columns": len(frame.columns),
        "repetitions": repeats,
        "warmups_discarded": warmups,
        "file_bytes": {"csv": csv_path.stat().st_size, "parquet": parquet_path.stat().st_size},
        "csv_read_seconds": summarize(csv_samples),
        "parquet_read_seconds": summarize(parquet_samples),
        "samples": {"csv": csv_samples, "parquet": parquet_samples},
    }


def measure_drift(rows: int, repeats: int, warmups: int) -> dict:
    reference_frame = build_frame(rows, SEED)
    current_frame = reference_frame.copy(deep=True)
    current_frame["income"] = current_frame["income"] + 5000
    contract = load_benchmark_contract(rows)
    config = DriftConfig()
    numeric_columns = ["age", "income", "target"]

    def run_metric(metric: str) -> tuple[float, list[float]]:
        started = time.perf_counter()
        values: list[float] = []
        for name in numeric_columns:
            before = reference_frame[name].to_numpy()
            after = current_frame[name].to_numpy()
            if metric == "PSI":
                values.append(population_stability_index(before, after, bins=config.numeric_bins))
            elif metric == "KS":
                values.append(float(ks_2samp(before, after).statistic))
        if metric == "Jensen Shannon":
            values = [
                jensen_shannon_divergence(
                    reference_frame["country"].tolist(), current_frame["country"].tolist()
                )
            ]
        return time.perf_counter() - started, values

    timings: dict[str, list[float]] = {name: [] for name in ("PSI", "KS", "Jensen Shannon")}
    effect_sizes: dict[str, list[float]] = {name: [] for name in timings}

    def run_all() -> None:
        for metric in timings:
            elapsed, values = run_metric(metric)
            timings[metric].append(elapsed)
            effect_sizes[metric] = values

    for _ in range(warmups):
        run_all()
    for metric in timings:
        timings[metric].clear()
    for _ in range(repeats):
        run_all()
    assessment = compare_frames(reference_frame, current_frame, contract, config)
    return {
        "rows_per_frame": rows,
        "columns": 4,
        "repetitions": repeats,
        "warmups_discarded": warmups,
        "seconds": {name: summarize(values) for name, values in timings.items()},
        "samples_seconds": timings,
        "effect_sizes": {name: values for name, values in effect_sizes.items()},
        "drift_detected": assessment.drift_detected,
    }


def independent_psi(reference: np.ndarray, current: np.ndarray, bins: int = 10) -> float:
    """Reference implementation used only to check the production PSI result."""
    edges = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1))[1:-1])
    edges = np.concatenate(([-np.inf], edges, [np.inf]))
    left = np.histogram(reference, bins=edges)[0].astype(float)
    right = np.histogram(current, bins=edges)[0].astype(float)
    left = (left + 1e-6) / (left.sum() + 1e-6 * len(left))
    right = (right + 1e-6) / (right.sum() + 1e-6 * len(right))
    return float(np.sum((right - left) * np.log(right / left)))


def measure_statistical_analysis() -> dict:
    quality, drift_config, contract = config_objects()
    fixtures = make_fixtures()
    fixture_results = {}
    for name in FIXTURE_NAMES:
        frame = fixtures[name]
        gate = score_results(run_checks(frame, contract, quality), quality)
        statuses = {
            result.check_name: result.status for result in run_checks(frame, contract, quality)
        }
        fixture_results[name] = {
            "rows": len(frame),
            "score": gate.score,
            "decision": gate.decision,
            "checks_fired": {
                check: status for check, status in statuses.items() if status != "PASS"
            },
        }

    normal = fixtures["normal"]
    shifted = fixtures["distribution_shift"]
    same = compare_frames(normal, normal.copy(), contract, drift_config)
    shift = compare_frames(normal, shifted, contract, drift_config)

    numeric_ref = normal["income"].dropna().to_numpy()
    numeric_shift = shifted["income"].dropna().to_numpy()
    local_psi = population_stability_index(numeric_ref, numeric_shift)
    hand_psi = independent_psi(numeric_ref, numeric_shift)
    local_ks = compare_numeric(numeric_ref, numeric_shift, drift_config)
    scipy_ks = ks_2samp(numeric_ref, numeric_shift)

    sample_experiment = []
    rng = np.random.default_rng(SEED)
    for rows in (100, 1_000, 10_000, 100_000):
        reference = rng.uniform(0, 1, rows)
        current = reference + 0.01
        result = compare_numeric(reference, current, DriftConfig(psi_warn=1, psi_drift=2))
        sample_experiment.append(
            {
                "rows_per_sample": rows,
                "ks_pvalue": result.ks_pvalue,
                "ks_statistic": result.ks_statistic,
                "psi": result.psi,
                "effect_size_threshold": drift_config.ks_min_effect_size,
                "ks_effect_flag": result.effect_size_significant,
                "drift_detected": result.drift_detected,
            }
        )

    evidently_result = {"status": "not measured", "reason": "Evidently import or report failed"}
    try:
        from evidently import DataDefinition, Dataset, Report
        from evidently.presets import DataDriftPreset

        schema = DataDefinition(
            numerical_columns=["income", "age", "target"], categorical_columns=["country"]
        )
        report = Report([DataDriftPreset()]).run(
            Dataset.from_pandas(shifted, data_definition=schema),
            Dataset.from_pandas(normal, data_definition=schema),
        )
        share = float(report.dict()["metrics"][0]["value"]["share"])
        local_share = sum(item["drift_detected"] for item in shift.details) / len(shift.details)
        evidently_result = {
            "status": "measured",
            "evidently_dataset_drift_share": share,
            "local_flag_share": local_share,
            "absolute_difference": abs(share - local_share),
            "note": (
                "Evidently uses its preset method; PSI is compared with the independent formula."
            ),
        }
    except Exception as error:
        evidently_result["reason"] = f"{type(error).__name__}: {error}"

    return {
        "fixtures": fixture_results,
        "normal_vs_normal": {
            "drift_detected": same.drift_detected,
            "details": same.details,
        },
        "normal_vs_distribution_shift": {
            "drift_detected": shift.drift_detected,
            "details": shift.details,
        },
        "metric_cross_checks": {
            "psi_local": local_psi,
            "psi_independent": hand_psi,
            "psi_absolute_difference": abs(local_psi - hand_psi),
            "ks_local_statistic": local_ks.ks_statistic,
            "ks_scipy_statistic": float(scipy_ks.statistic),
            "ks_statistic_absolute_difference": abs(local_ks.ks_statistic - scipy_ks.statistic),
            "ks_local_pvalue": local_ks.ks_pvalue,
            "ks_scipy_pvalue": float(scipy_ks.pvalue),
            "ks_pvalue_absolute_difference": abs(local_ks.ks_pvalue - scipy_ks.pvalue),
            "evidently": evidently_result,
        },
        "ks_sample_size_experiment": sample_experiment,
    }


def measure_ml_demo() -> dict:
    result = subprocess.run(
        [sys.executable, str(ROOT / "examples" / "ml_pipeline" / "run_demo.py")],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    output = result.stdout
    patterns = {
        "healthy_clean_accuracy": r"Healthy training data -> clean holdout accuracy: ([0-9.]+)",
        "healthy_model_corrupt_accuracy": (
            r"Healthy trained model -> corrupted data accuracy: ([0-9.]+)"
        ),
        "corrupted_training_clean_accuracy": (
            r"Corrupted training data -> clean holdout accuracy: ([0-9.]+)"
        ),
        "gate": r"Gate decision for corrupted data: ([A-Z]+) \(([0-9.]+)/100\)",
    }
    parsed = {}
    for field, pattern in patterns.items():
        match = re.search(pattern, output)
        if match:
            parsed[field] = match.groups()
    return {"parsed": parsed, "stdout": output, "exit_code": result.returncode}


def collect_machine() -> dict:
    machine = {
        "os": platform.platform(),
        "python": platform.python_version(),
        "physical_cores": psutil.cpu_count(logical=False),
        "logical_cores": psutil.cpu_count(logical=True),
        "ram_gib": round(psutil.virtual_memory().total / 1024**3, 2),
        "cpu_model": platform.processor() or "not measured: Windows CIM and systeminfo are blocked",
        "postgres_mode": "native Windows service, localhost:5432",
        "postgres_version": "not measured",
        "api_mode": "native process launched by benchmark harness if local DB is reachable",
        "docker_mode": "not measured: Docker Desktop pipe access is denied in this environment",
    }
    try:
        from app.core.database import database_url, make_engine

        test_url = database_url(test=True)
        if urlparse(test_url).path.lstrip("/") != "datagate_test":
            raise RuntimeError("TEST_DATABASE_URL must point to datagate_test")
        with make_engine(test_url).connect() as connection:
            machine["postgres_version"] = connection.execute(text("select version()")).scalar()
    except Exception as error:
        machine["postgres_version"] = f"not measured: {type(error).__name__}: {error}"
    return machine


class LocalApi:
    """Start the API against only the guarded test database and temporary object root."""

    def __init__(self) -> None:
        self.process = None
        self.log_handle = None
        self.base_url = ""
        self.engine = None
        self.token = ""
        self.user_id = None
        self.created: list[tuple[str, str, list[str], list[str]]] = []

    def __enter__(self):
        from alembic import command
        from alembic.config import Config
        from app.auth import create_access_token
        from app.core.database import database_url, make_engine
        from app.models import UserRecord

        test_url = database_url(test=True)
        if urlparse(test_url).path.lstrip("/") != "datagate_test":
            raise RuntimeError("API benchmarks are restricted to datagate_test")
        os.environ["DATABASE_URL"] = test_url
        os.environ["JWT_SECRET_KEY"] = JWT_SECRET
        config = Config(str(ROOT / "alembic.ini"))
        command.upgrade(config, "head")
        self.engine = make_engine(test_url)
        session_factory = sessionmaker(self.engine, expire_on_commit=False)
        with session_factory.begin() as session:
            user = UserRecord(
                username=f"benchmark-{uuid4()}", password_hash="benchmark", role="Admin"
            )
            session.add(user)
            session.flush()
            self.user_id = user.id
            self.token = create_access_token(user)

        TEMP_ROOT.mkdir(exist_ok=True)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        self.base_url = f"http://127.0.0.1:{port}"
        env = os.environ.copy()
        env["DATABASE_URL"] = test_url
        env["JWT_SECRET_KEY"] = JWT_SECRET
        env["OBJECT_STORAGE_BACKEND"] = "local"
        env["OBJECT_STORAGE_PATH"] = str(TEMP_ROOT / "objects")
        self.log_handle = (TEMP_ROOT / "api.log").open("wb")
        self.process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--app-dir",
                "backend",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--log-level",
                "warning",
            ],
            cwd=ROOT,
            env=env,
            stdout=self.log_handle,
            stderr=subprocess.STDOUT,
        )
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise RuntimeError("API process exited; see .benchmarks-tmp/api.log")
            try:
                if httpx.get(f"{self.base_url}/health", timeout=1).status_code == 200:
                    return self
            except httpx.HTTPError:
                time.sleep(0.2)
        raise RuntimeError("API did not become healthy within 30 seconds")

    def client(self) -> httpx.Client:
        return httpx.Client(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {self.token}"},
            timeout=120,
        )

    def setup_dataset(self, client: httpx.Client, rows: int, frame: pd.DataFrame) -> dict:
        suffix = uuid4().hex
        contract_name = f"benchmark_{rows}_{suffix}"
        dataset_response = client.post("/datasets", json={"name": f"bench-{suffix}"})
        dataset_response.raise_for_status()
        dataset = dataset_response.json()
        contract = (
            f"name: {contract_name}\nversion: 1\nmin_rows: {rows}\nmax_rows: {rows}\n"
            "columns:\n"
            "  age:\n    type: integer\n    nullable: false\n    minimum: 18\n    maximum: 80\n"
            "  income:\n    type: number\n    nullable: false\n    minimum: 0\n"
            "    maximum: 1000000\n"
            "  country:\n    type: string\n    nullable: false\n    allowed_values: [US, UK, IN]\n"
            "  target:\n    type: integer\n    nullable: false\n    allowed_values: [0, 1]\n"
        )
        contract_response = client.post(
            "/contracts", content=contract, headers={"Content-Type": "application/yaml"}
        )
        contract_response.raise_for_status()
        body = frame.to_csv(index=False).encode("utf-8")
        return {
            "dataset_id": dataset["id"],
            "contract_name": contract_name,
            "contract_id": contract_response.json()["id"],
            "body": body,
            "version_ids": [],
            "run_ids": [],
        }

    def upload_and_gate(self, client: httpx.Client, dataset: dict) -> dict:
        started = time.perf_counter()
        upload_started = time.perf_counter()
        version_response = client.post(
            f"/datasets/{dataset['dataset_id']}/versions",
            content=dataset["body"],
            headers={"Content-Type": "text/csv"},
        )
        version_response.raise_for_status()
        upload_seconds = time.perf_counter() - upload_started
        version = version_response.json()
        dataset["version_ids"].append(version["id"])
        gate_started = time.perf_counter()
        gate_response = client.post(
            "/pipeline/quality-gate",
            json={"dataset_version_id": version["id"], "contract_name": dataset["contract_name"]},
        )
        gate_response.raise_for_status()
        gate_seconds = time.perf_counter() - gate_started
        gate = gate_response.json()
        dataset["run_ids"].append(gate["run_id"])
        return {
            "total_seconds": time.perf_counter() - started,
            "upload_seconds": upload_seconds,
            "gate_seconds": gate_seconds,
            "decision": gate["decision"],
            "score": gate["score"],
        }

    def cleanup_dataset(self, client: httpx.Client, dataset: dict) -> None:
        with Session(self.engine) as session, session.begin():
            if dataset["version_ids"]:
                for drift_run in session.scalars(
                    select(DriftRunRecord).where(
                        (DriftRunRecord.current_version_id.in_(dataset["version_ids"]))
                        | (DriftRunRecord.reference_version_id.in_(dataset["version_ids"]))
                    )
                ):
                    session.delete(drift_run)
                for run in session.scalars(
                    select(QualityRunRecord).where(
                        QualityRunRecord.dataset_version_id.in_(dataset["version_ids"])
                    )
                ):
                    session.delete(run)
        client.delete(f"/datasets/{dataset['dataset_id']}").raise_for_status()
        with Session(self.engine) as session, session.begin():
            contract = session.get(ContractRecord, dataset["contract_id"])
            if contract is not None:
                session.delete(contract)

    def __exit__(self, *_exc) -> None:
        from app.models import UserRecord

        if self.process is not None:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
        if self.log_handle:
            self.log_handle.close()
        if self.engine is not None and self.user_id is not None:
            with Session(self.engine) as session, session.begin():
                user = session.get(UserRecord, self.user_id)
                if user is not None:
                    session.delete(user)
            self.engine.dispose()


def measure_end_to_end(repeats: int, warmups: int) -> dict:
    samples_by_size = {}
    try:
        with LocalApi() as api:
            for rows in DEFAULT_SIZES:
                frame = build_frame(rows, SEED)
                client = api.client()
                dataset = api.setup_dataset(client, rows, frame)
                samples = repeat_samples(
                    lambda: api.upload_and_gate(client, dataset), repeats, warmups
                )
                api.cleanup_dataset(client, dataset)
                samples_by_size[str(rows)] = {
                    "rows": rows,
                    "repetitions": repeats,
                    "warmups_discarded": warmups,
                    "total_seconds": summarize([item["total_seconds"] for item in samples]),
                    "upload_seconds": summarize([item["upload_seconds"] for item in samples]),
                    "gate_seconds": summarize([item["gate_seconds"] for item in samples]),
                    "decision": samples[-1]["decision"],
                    "score": samples[-1]["score"],
                    "internal_gate_stage_split": "not measured: endpoint exposes no stage timing",
                    "samples": samples,
                }
                client.close()
        return {"status": "measured", "sizes": samples_by_size}
    except Exception as error:
        return {
            "status": "not measured",
            "reason": f"{type(error).__name__}: {error}",
            "sizes": samples_by_size,
        }


async def load_scenario(
    client: httpx.AsyncClient, endpoint: str, body: dict | None, seconds: int, concurrency: int
) -> dict:
    latencies: list[float] = []
    failures = 0
    completed = 0
    run_ids: list[str] = []
    deadline = time.monotonic() + seconds
    lock = asyncio.Lock()

    async def one_worker() -> None:
        nonlocal failures, completed
        while time.monotonic() < deadline:
            started = time.perf_counter()
            try:
                if endpoint == "/health":
                    response = await client.get(endpoint)
                else:
                    response = await client.post(endpoint, json=body)
                elapsed = time.perf_counter() - started
                async with lock:
                    latencies.append(elapsed)
                    completed += 1
                    if response.status_code != 200:
                        failures += 1
                    elif endpoint != "/health":
                        run_ids.append(response.json()["run_id"])
            except Exception:
                elapsed = time.perf_counter() - started
                async with lock:
                    latencies.append(elapsed)
                    completed += 1
                    failures += 1

    await asyncio.gather(*(one_worker() for _ in range(concurrency)))
    ordered = np.asarray(latencies)
    return {
        "seconds": seconds,
        "concurrency": concurrency,
        "requests": completed,
        "requests_per_second": completed / seconds,
        "p50_seconds": float(np.percentile(ordered, 50)) if len(ordered) else None,
        "p95_seconds": float(np.percentile(ordered, 95)) if len(ordered) else None,
        "p99_seconds": float(np.percentile(ordered, 99)) if len(ordered) else None,
        "error_rate": failures / completed if completed else None,
        "latency_samples_seconds": latencies,
        "run_ids": run_ids,
    }


def measure_api_load(seconds: int, repeats: int, warmups: int) -> dict:
    scenarios = {}
    run_ids: list[str] = []
    try:
        with LocalApi() as api:
            with api.client() as setup_client:
                dataset = api.setup_dataset(setup_client, 10_000, build_frame(10_000, SEED))
                version_response = setup_client.post(
                    f"/datasets/{dataset['dataset_id']}/versions",
                    content=dataset["body"],
                    headers={"Content-Type": "text/csv"},
                )
                version_response.raise_for_status()
                version = version_response.json()
                dataset["version_ids"].append(version["id"])
            for endpoint in ("/health", "/pipeline/quality-gate"):
                for concurrency in (1, 5, 20):
                    key = f"{endpoint}@{concurrency}"
                    values = []

                    async def execute_once():
                        async with httpx.AsyncClient(
                            base_url=api.base_url,
                            headers={"Authorization": f"Bearer {api.token}"},
                            timeout=30,
                            limits=httpx.Limits(max_connections=concurrency + 5),
                        ) as client:
                            body = None
                            if endpoint != "/health":
                                body = {
                                    "dataset_version_id": version["id"],
                                    "contract_name": dataset["contract_name"],
                                }
                            return await load_scenario(client, endpoint, body, seconds, concurrency)

                    for index in range(warmups + repeats):
                        measured = asyncio.run(execute_once())
                        if endpoint == "/pipeline/quality-gate":
                            run_ids.extend(measured["run_ids"])
                        measured.pop("run_ids", None)
                        if index >= warmups:
                            values.append(measured)
                    scenarios[key] = {
                        "repetitions": repeats,
                        "warmups_discarded": warmups,
                        "requests_per_second": summarize(
                            [item["requests_per_second"] for item in values]
                        ),
                        "p50_seconds": summarize([item["p50_seconds"] for item in values]),
                        "p95_seconds": summarize([item["p95_seconds"] for item in values]),
                        "p99_seconds": summarize([item["p99_seconds"] for item in values]),
                        "error_rate": summarize([item["error_rate"] for item in values]),
                        "samples": values,
                    }
            dataset["run_ids"].extend(run_ids)
            with api.client() as cleanup_client:
                api.cleanup_dataset(cleanup_client, dataset)
        return {"status": "measured", "dataset_rows": 10_000, "scenarios": scenarios}
    except Exception as error:
        return {
            "status": "not measured",
            "reason": f"{type(error).__name__}: {error}",
            "scenarios": scenarios,
        }


def measure_worker(repeats: int, warmups: int) -> dict:
    from app.core.database import database_url, make_engine
    from app.models import DeadLetterRecord, OutboxEventRecord

    test_url = database_url(test=True)
    if urlparse(test_url).path.lstrip("/") != "datagate_test":
        return {"status": "not measured", "reason": "TEST_DATABASE_URL is not datagate_test"}
    engine = make_engine(test_url)
    factory = sessionmaker(engine, expire_on_commit=False)
    previous_log_level = logging.root.manager.disable
    logging.disable(logging.CRITICAL)

    def batch() -> dict:
        key_prefix = f"bench-worker-{uuid4()}"
        with Session(engine) as session, session.begin():
            session.add_all(
                [
                    OutboxEventRecord(
                        event_type="benchmark.noop",
                        payload={"index": index},
                        idempotency_key=f"{key_prefix}:{index}",
                    )
                    for index in range(1000)
                ]
            )
        started = time.perf_counter()
        processed = 0
        while processed < 1000:
            result = process_one(factory, lambda _message: None)
            if result == "COMPLETED":
                processed += 1
            elif result == "EMPTY":
                time.sleep(0.01)
        elapsed = time.perf_counter() - started
        with Session(engine) as session, session.begin():
            session.query(OutboxEventRecord).filter(
                OutboxEventRecord.idempotency_key.startswith(key_prefix)
            ).delete(synchronize_session=False)
        return {"events": processed, "seconds": elapsed, "events_per_second": processed / elapsed}

    try:
        raw = repeat_samples(batch, repeats, warmups)
        dead_samples = []
        for sample_index in range(warmups + repeats):
            key = f"bench-dead-{uuid4()}"
            with Session(engine) as session, session.begin():
                session.add(
                    OutboxEventRecord(
                        event_type="benchmark.fail",
                        payload={"fails": True},
                        idempotency_key=key,
                        max_attempts=5,
                    )
                )
            started = time.perf_counter()
            attempt = 0
            while True:
                outcome = process_one(
                    factory,
                    lambda _message: (_ for _ in ()).throw(
                        RuntimeError("permanent benchmark failure")
                    ),
                    base_delay_seconds=1,
                )
                if outcome == "DEAD":
                    break
                if outcome == "RETRY":
                    attempt += 1
                    time.sleep(2 ** (attempt - 1))
                    with Session(engine) as session:
                        event = session.scalar(
                            select(OutboxEventRecord).where(
                                OutboxEventRecord.idempotency_key == key
                            )
                        )
                        if event and event.available_at:
                            wait = (event.available_at - datetime.now(UTC)).total_seconds()
                            if wait > 0:
                                time.sleep(wait)
                else:
                    time.sleep(0.05)
            elapsed = time.perf_counter() - started
            if sample_index >= warmups:
                dead_samples.append(elapsed)
            with Session(engine) as session, session.begin():
                event = session.scalar(
                    select(OutboxEventRecord).where(OutboxEventRecord.idempotency_key == key)
                )
                if event:
                    dead = session.scalar(
                        select(DeadLetterRecord).where(DeadLetterRecord.outbox_event_id == event.id)
                    )
                    if dead:
                        session.delete(dead)
                    session.delete(event)
        return {
            "status": "measured",
            "events_per_batch": 1000,
            "configured_attempts": 5,
            "retry_base_seconds": 1,
            "retry_delays_seconds": [1, 2, 4, 8],
            "throughput_events_per_second": summarize([item["events_per_second"] for item in raw]),
            "dead_letter_seconds": summarize(dead_samples),
            "throughput_samples": raw,
            "dead_letter_samples": dead_samples,
        }
    except Exception as error:
        return {"status": "not measured", "reason": f"{type(error).__name__}: {error}"}
    finally:
        logging.disable(previous_log_level)
        engine.dispose()


def measure_tests() -> dict:
    tests = [
        sys.executable,
        "-m",
        "pytest",
        "--collect-only",
        "-q",
        "--basetemp=.pytest-tmp",
    ]
    collected = subprocess.run(tests, cwd=ROOT, capture_output=True, text=True, timeout=180)
    test_count = sum(1 for line in collected.stdout.splitlines() if "::" in line)
    resilience_file = ROOT / "backend" / "tests" / "integration" / "test_worker_resilience.py"
    resilience_count = sum(
        line.startswith("def test_") or line.startswith("    def test_")
        for line in resilience_file.read_text(encoding="utf-8").splitlines()
    )
    try:
        import pytest_cov  # noqa: F401

        coverage_command = [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "--cov=backend/app",
            "--cov-report=json:docs/benchmarks/coverage.json",
            "--basetemp=.pytest-tmp",
        ]
        coverage_run = subprocess.run(
            coverage_command, cwd=ROOT, capture_output=True, text=True, timeout=1800
        )
        coverage_status = "measured" if coverage_run.returncode == 0 else "failed"
        coverage_reason = coverage_run.stdout + coverage_run.stderr
    except ImportError:
        coverage_status = "not measured"
        coverage_reason = (
            "pytest-cov is declared in pyproject.toml but is not installed in this venv"
        )
    return {
        "pytest_collection_status": "measured" if collected.returncode == 0 else "failed",
        "collected_test_count": test_count,
        "collection_output": collected.stdout[-2000:],
        "coverage_status": coverage_status,
        "coverage_percent": None,
        "coverage_reason": coverage_reason,
        "resilience_test_count": resilience_count,
    }


def measure_bottlenecks(quality: dict, end_to_end: dict) -> dict:
    a_sizes = [int(size) for size in quality]
    small = quality[str(min(a_sizes))]
    large = quality[str(max(a_sizes))]
    elapsed_ratio = large["latency_seconds"]["median"] / small["latency_seconds"]["median"]
    row_ratio = max(a_sizes) / min(a_sizes)
    api_status = end_to_end.get("status")
    api_sizes = end_to_end.get("sizes", {}) if api_status == "measured" else {}
    a_million = large["peak_rss_mib"]["median"]
    slowest = {str(size): quality[str(size)]["slowest_check"] for size in a_sizes}
    return {
        "quality_latency_growth_ratio_10k_to_1m": elapsed_ratio,
        "row_count_growth_ratio_10k_to_1m": row_ratio,
        "quality_growth_interpretation": "approximately linear"
        if elapsed_ratio <= row_ratio * 1.5
        else "superlinear",
        "peak_rss_mib_at_1m_rows": a_million,
        "peak_rss_mib_per_million_rows": a_million,
        "quality_slowest_check_by_size": slowest,
        "api_end_to_end_stage_bottleneck": (
            {size: item["gate_seconds"]["median"] for size, item in api_sizes.items()}
            if api_sizes
            else "not measured"
        ),
        "api_note": (
            "Total upload and gate are timed separately. Internal endpoint stages are not timed."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--warmups", type=int, default=1)
    parser.add_argument("--api-load-seconds", type=int, default=30)
    args = parser.parse_args()
    if args.repeats < 5 or args.warmups < 1:
        parser.error("Use at least five measured repetitions and one discarded warmup")
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    machine = collect_machine()
    print(json.dumps({"machine": machine}, indent=2), flush=True)

    quality = {}
    loading = {}
    drift = {}
    for rows in DEFAULT_SIZES:
        print(f"Quality and file loading at {rows:,} rows", flush=True)
        quality[str(rows)] = measure_quality(rows, args.repeats, args.warmups)
        loading[str(rows)] = measure_loading(rows, args.repeats, args.warmups)
        print(f"Drift comparisons at {rows:,} rows", flush=True)
        drift[str(rows)] = measure_drift(rows, args.repeats, args.warmups)

    statistical = measure_statistical_analysis()
    print("Running healthy and corrupted sklearn demo", flush=True)
    ml_demo = measure_ml_demo()
    print("Measuring API upload and gate path", flush=True)
    end_to_end = measure_end_to_end(args.repeats, args.warmups)
    print("Measuring API concurrency scenarios", flush=True)
    api_load = measure_api_load(args.api_load_seconds, args.repeats, args.warmups)
    print("Measuring outbox throughput and dead lettering", flush=True)
    worker = measure_worker(args.repeats, args.warmups)
    test_results = measure_tests()
    data = {
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "seed": SEED,
        "repetitions": args.repeats,
        "warmups_discarded": args.warmups,
        "machine": machine,
        "A_quality_engine": quality,
        "B_data_loading": loading,
        "C_drift_detection": drift,
        "D_end_to_end_quality_gate": end_to_end,
        "E_api_load": api_load,
        "F_worker_throughput": worker,
        "G_scaling_analysis": measure_bottlenecks(quality, end_to_end),
        "H_statistical_analysis": statistical,
        "I_ml_demo": ml_demo,
        "J_test_coverage": test_results,
        "method": {
            "quality": (
                "Fresh Python process per run. Generated input has four columns. Timing covers "
                "checks and scoring. RSS includes the interpreter and frame."
            ),
            "loading": (
                "File writes are excluded. Files are generated once per size, then each read "
                "is timed independently."
            ),
            "drift": (
                "PSI and KS use three numeric columns. Jensen Shannon uses one categorical "
                "column. The frame has four columns."
            ),
            "api": (
                "Native uvicorn process against datagate_test. Upload and gate are timed. "
                "Dataset generation and setup are excluded."
            ),
            "worker": (
                "PostgreSQL outbox rows in datagate_test. The successful handler is a no op. "
                "Each event is claimed and acknowledged in the database."
            ),
        },
    }
    RESULTS_PATH.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Wrote raw results to {RESULTS_PATH}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
