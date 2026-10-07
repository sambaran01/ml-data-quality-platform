# ML Data Quality Gate and Incident Platform

A small platform that checks machine learning data, explains each result, and records incidents for blocked runs.

![CI](https://github.com/sambaran01/ml-data-quality-platform/actions/workflows/ci.yml/badge.svg)

## Summary

A data contract is a versioned YAML file that describes the expected columns, types, ranges, and allowed values in a dataset. A quality gate runs those rules and returns `PASS`, `WARN`, or `BLOCK` with a score and evidence. An incident is a saved record that asks an operator to review a blocked run.

The headline demo loads healthy data as v1, corrupted data as v2, and repaired data as v3. Standalone scoring of those fixture inputs, without a drift reference, measured scores of 100 for v1, 50 for v2, and 100 for v3. The gate blocks v2. A model trained on healthy data reached 0.725 accuracy on a clean holdout and 0.569 on corrupted data. Training on corrupted data reached 0.522 on the clean holdout.

## The Problem

Machine learning services can stay available while the data they receive becomes unsafe. A model may return predictions successfully and still give poor answers.

1. A source system adds a column or changes a column type. The model may read the wrong value or fail during prediction.
2. A required field becomes mostly empty. The model fills gaps with defaults or imputed values and loses useful signal.
3. A numeric field moves outside its expected range. A model trained for adult ages may receive a value outside its contract bounds.
4. A category changes from a known value such as `US` to `unknown`. The model may encode the new value incorrectly or treat it as missing.

## How It Works

1. A pipeline registers a dataset and uploads an immutable CSV version.
2. The API loads the matching data contract and checks the file against its schema and quality rules.
3. The drift library compares the current dataset with a reference. Drift means a meaningful change in a data distribution over time.
4. The scorer combines check results into a score and a decision. It returns the reasons behind that decision.
5. A blocked run saves an event in the Postgres outbox. An outbox is a database table that stores work in the same transaction as the quality result.
6. The worker reads the event, creates or updates an incident, and sends a log notification. A Slack webhook can be enabled with an environment variable.
7. An operator reviews the evidence, acknowledges the incident, and resolves it after corrected data passes the gate.

## Architecture

The quality and drift libraries contain the core checks. FastAPI handles requests and database work. The worker handles durable events and notifications.

**System architecture**

```mermaid
flowchart LR
    Pipeline[ML pipeline or CLI] -->|register, upload, gate| API[FastAPI modular monolith]
    Dashboard[React and TypeScript dashboard] -->|JSON API| API
    API -->|authorize requests| Auth[JWT roles]
    API -->|load rules| Contracts[Git YAML contracts and config]
    API -->|evaluate| Quality[Pure quality library]
    API -->|compare distributions| Drift[Pure drift library]
    API -->|persist users, runs, checks, incidents| DB[(PostgreSQL)]
    API -->|store dataset bytes| ObjectStorage[ObjectStorage interface]
    ObjectStorage --> Local[LocalStorage]
    ObjectStorage --> S3[S3Storage]
    API -->|same transaction as blocked run| Outbox[(Postgres outbox)]
    Outbox -->|claim with SKIP LOCKED| Worker[Worker process]
    Worker -->|incident, event, receipt| DB
    Worker -->|send notification| Notifier[Notifier interface]
    Notifier --> Log[Log notifier]
    Notifier --> Slack[Optional Slack webhook]
    Prometheus[Prometheus] -->|scrape /metrics| API
    Grafana[Grafana] -->|query metrics| Prometheus
```

The API coordinates storage, persistence, and the pure evaluation libraries. The outbox records notification work in the same database transaction as a blocked quality run, so the worker can recover it after a restart.

**Demo sequence**

```mermaid
sequenceDiagram
    actor Pipeline
    actor Operator
    participant API as FastAPI
    participant DB as Postgres
    participant Worker
    participant Notify as Notifier
    Pipeline->>API: Upload v1 and run gate
    API->>DB: Save healthy run
    Pipeline->>API: Upload v2 and run gate
    API->>DB: Save BLOCK result and outbox event
    Worker->>DB: Claim event and create incident
    Worker->>Notify: Send incident notification
    Operator->>API: Acknowledge incident
    Pipeline->>API: Upload v3 and run gate
    Operator->>API: Resolve incident
```

| Component | Local setup | AWS setup |
|---|---|---|
| API and worker | Python processes or Compose containers | ECS with Fargate |
| Database | Native PostgreSQL or Compose PostgreSQL | Private RDS for PostgreSQL |
| Dataset objects | Local file storage | S3 |
| Event queue | PostgreSQL outbox | PostgreSQL outbox; an SQS adapter remains future work |
| Metrics | Prometheus and Grafana in the Compose monitoring profile | No cloud metrics stack is provisioned by the current Terraform |
| Network | Local ports | VPC, public ALB, private application and database subnets |

## Tech Stack

| Layer | Technology | Why we chose it |
|---|---|---|
| API | `FastAPI`, `Pydantic`, `Uvicorn` | Typed request validation and a small Python service |
| Quality | `pandas`, `numpy` | Readable tabular checks with numeric primitives |
| Drift | `scipy` | KS testing with configured effect size handling |
| Storage | PostgreSQL, SQLAlchemy, Alembic | Durable records and versioned schemas |
| Events | PostgreSQL outbox | Atomic event creation and recoverable worker claims |
| Dashboard | React, TypeScript, Vite, Tailwind CSS, Recharts | A typed browser interface with trend and drift charts |
| Containers | Docker Compose, Nginx | A small local stack with static frontend delivery |
| Monitoring | Prometheus, Grafana | Request, run, queue, worker, and incident metrics |
| Cloud | Terraform, AWS ECS, RDS, S3, ECR | A modular path to a small AWS demonstration environment |
| Tests and style | `pytest`, `httpx`, Ruff | Focused API and library tests plus consistent Python style |

| Technology not used | Reason |
|---|---|
| `Kafka` | The PostgreSQL outbox meets the current event volume and keeps local setup simple. |
| `Spark` | The measured workload fits an in memory pandas process on this machine. |
| `Kubernetes` | One API and one worker do not need a cluster for this demonstration. |
| `Redis` | PostgreSQL already provides persistence and safe queue claiming. |

## Quick Start

### Native Python and PostgreSQL

Use Python 3.12 and a running PostgreSQL database. Create `.venv` yourself, then install the project and development tools. Copy `.env.example` to `.env` and set `DATABASE_URL`, `TEST_DATABASE_URL`, and a random `JWT_SECRET_KEY` with at least 32 characters. Keep the test URL pointed at `datagate_test`. The `.env` file is ignored by Git.

```powershell
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m alembic upgrade head
python scripts/create_admin.py demo-admin
```

Start the API and worker in separate terminals:

```powershell
uvicorn app.main:app --app-dir backend --reload --env-file .env
python -m app.workers.worker
```

Start the dashboard in another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`, sign in with the admin account, and load the demo from the repository root:

```powershell
$env:DATAGATE_USERNAME = "demo-admin"
$env:DATAGATE_PASSWORD = "the password entered above"
$env:DATAGATE_API_URL = "http://localhost:8000"
python examples/dashboard/seed_demo.py
```

The API health response is `{"status":"healthy"}`. The seeder prints the v1, v2, and v3 decisions and scores, then resolves incidents after v3 passes.

### Docker Compose

Docker Compose uses its own Postgres database and credentials. The Compose database does not publish port `5432` and does not use the host database URLs.

```powershell
docker compose up --build -d
docker compose exec api python scripts/create_admin.py demo-admin
```

Set the same username and password in the shell, then run the seeder in the API container:

```powershell
$env:DATAGATE_USERNAME = "demo-admin"
$env:DATAGATE_PASSWORD = "the password entered above"
docker compose exec -e DATAGATE_USERNAME=$env:DATAGATE_USERNAME -e DATAGATE_PASSWORD=$env:DATAGATE_PASSWORD api python examples/dashboard/seed_demo.py
```

The API is at `http://localhost:8000` and the dashboard is at `http://localhost:5173`. Check the API with `Invoke-RestMethod http://localhost:8000/health`. Stop the services with `docker compose down`.

### Monitoring Profile

The monitoring profile adds Prometheus and Grafana to Compose:

```powershell
docker compose --profile monitoring up --build -d
```

Prometheus is at `http://localhost:9090`. Grafana is at `http://localhost:3000`; its default local login is `admin` with password `admin`. Change that password for shared environments. Stop all services with `docker compose --profile monitoring down`.

## Usage

### CLI

The CLI reads a CSV and a YAML contract. It returns exit code `0` for `PASS` or `WARN`, and exit code `2` for `BLOCK` or a usage error. These fixture runs were executed directly: the healthy fixture returned `PASS` and exit code `0`; the corrupted fixture returned `BLOCK` and exit code `2`.

```powershell
python -m app.cli check --data datasets/fixtures/normal.csv --contract contracts/customer_data.yaml
python -m app.cli check --data datasets/fixtures/corrupted.csv --contract contracts/customer_data.yaml
```

### API

Sign in to obtain a bearer token. The examples use the checked in contract and fixture files.

```powershell
$login = Invoke-RestMethod http://localhost:8000/auth/login -Method Post -ContentType "application/json" -Body '{"username":"demo-admin","password":"your password"}'
$headers = @{ Authorization = "Bearer $($login.access_token)" }
$dataset = Invoke-RestMethod http://localhost:8000/datasets -Method Post -Headers $headers -ContentType "application/json" -Body '{"name":"customer-data"}'
$contract = Get-Content contracts/customer_data.yaml -Raw
Invoke-RestMethod http://localhost:8000/contracts -Method Post -Headers $headers -ContentType "application/yaml" -Body $contract
$csv = Get-Content datasets/fixtures/normal.csv -Raw
$version = Invoke-RestMethod "http://localhost:8000/datasets/$($dataset.id)/versions" -Method Post -Headers $headers -ContentType "text/csv" -Body $csv
$gateBody = @{ dataset_version_id = $version.id; contract_name = "customer_data" } | ConvertTo-Json
$gate = Invoke-RestMethod http://localhost:8000/pipeline/quality-gate -Method Post -Headers $headers -ContentType "application/json" -Body $gateBody
Invoke-RestMethod http://localhost:8000/quality-runs -Headers $headers
Invoke-RestMethod http://localhost:8000/incidents -Headers $headers
```

Read routes include dataset detail, quality run detail, drift results, score trend, dashboard summary, contract versions, and incident detail. To acknowledge or resolve an incident, post a transition body such as `{"to_status":"ACKNOWLEDGED","actor":"operator"}` or `{"to_status":"RESOLVED","actor":"operator"}` to `/incidents/{id}/transitions`.

| Role | Allowed actions |
|---|---|
| Admin | Read data, register, upload, and delete datasets, create contracts, run gates, and change incident status |
| Engineer | Read data, register, upload, and delete datasets, run gates, and change incident status |
| Viewer | Read dashboards, datasets, runs, drift results, contracts, and incidents |

`/health` and `/metrics` are open. The dashboard has Overview, Datasets, Incidents, and Contracts views. Dataset detail shows check results, score history, and drift comparisons. Incident detail shows the failing run and audited status changes.

## Data Contracts

A contract is the versioned agreement between a data producer and a model pipeline. The API validates each YAML contract and stores its source text and SHA256 hash.

```yaml
name: customer_data
version: 1
min_rows: 100
max_rows: 100000
allow_duplicates: false
columns:
  age:
    type: integer
    nullable: false
    minimum: 18
    maximum: 80
  income:
    type: number
    nullable: true
    minimum: 0
    maximum: 1000000
    max_missing_pct: 5
  country:
    type: string
    nullable: false
    allowed_values: [US, UK, IN]
    regex: "^[A-Z]{2}$"
  target:
    type: integer
    nullable: false
    allowed_values: [0, 1]
```

| Rule | Meaning |
|---|---|
| `type` | Expected scalar kind: integer, number, string, or boolean |
| `nullable` | Whether missing values are allowed |
| `minimum`, `maximum` | Numeric bounds, inclusive |
| `allowed_values` | Accepted categorical values |
| `regex` | Pattern required for a string value |
| `unique` | Require distinct non missing values in a column |
| `max_missing_pct` | Maximum allowed missing percentage for a column |
| `min_rows`, `max_rows` | Dataset row count limits |
| `allow_duplicates` | Permit repeated complete rows |

## Quality Checks and Scoring

Each check returns a status, severity, expected value, observed value, affected columns, and explanation. The weights and thresholds live in `config/quality.yaml`.

| Check | Detects | Default threshold or weight |
|---|---|---|
| Schema | Missing or unexpected columns | Weight 5; a failure is critical |
| Type | Values incompatible with declared types | Weight 5; a failure is critical |
| Missingness | Null values that violate nullability or contract limits | Weight 20; 20 percent is the configured critical level |
| Range | Numeric values outside contract bounds | Weight 20; a failure is critical |
| Categorical | Values outside allowed values or string patterns | Weight 20; any invalid share above 0 percent warns |
| Duplicates | Repeated complete rows when duplicates are disallowed | Weight 5; a failure is critical |
| Uniqueness | Repeated values in columns marked unique | Weight 5; a failure is critical |
| Row count | A row count outside contract limits | Weight 10; a failure is critical |
| Drift | A meaningful change from the selected reference | Weight 10; see drift thresholds below |

The score is the sum of each check weight multiplied by its credit. `PASS` earns full credit, `WARN` earns half credit, and `FAIL` earns zero. A critical failure or a score below 60 returns `BLOCK`. A score from 60 up to 98 returns `WARN`. A score of 98 or above returns `PASS`.

For the corrupted fixture, missingness earns 0 of 20, range earns 0 of 20, and categorical earns 10 of 20. The other checks earn their full weights. The measured score is 50 and the decision is `BLOCK`.

## Drift Detection

Drift is a change in the distribution of a field between a reference dataset and a current dataset. The platform uses three comparisons.

Population Stability Index, or PSI, compares the share of values in reference derived bins. Its formula is `Σ (qᵢ − pᵢ) ln(qᵢ / pᵢ)`, where `pᵢ` is the reference share and `qᵢ` is the current share in bin `i`. Small smoothing keeps empty bins finite. PSI is useful for readable numeric distribution movement.

The configured PSI calculation uses 10 reference quantile bins and an epsilon of `1e-6` for smoothing.

The Kolmogorov Smirnov test, or KS test, compares the empirical cumulative distributions of two numeric samples. Its statistic is the largest vertical gap between those curves. The p value measures evidence against equal distributions. A low p value alone does not prove a useful change, so the gate also requires the configured effect size unless PSI already crosses its drift threshold.

Jensen Shannon divergence compares categorical frequency distributions. It is symmetric, bounded, and handles categories that appear in only one sample. It fits category changes such as `US` becoming `unknown`.

| Method | Warning threshold | Drift threshold | Decision use |
|---|---:|---:|---|
| PSI | 0.10 | 0.25 | Drift at or above the configured drift threshold |
| KS | p value at or below 0.05 | Effect size at or above 0.10 | Both significance and effect size must pass |
| Jensen Shannon | 0.10 | 0.20 | Drift at or above the configured drift threshold |

Reference selection uses a pinned version when supplied. Otherwise it chooses the most recent healthy version for that dataset and contract.

## Incidents and Events

The incident lifecycle records the operator response to a failing check:

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> ACKNOWLEDGED
    OPEN --> RESOLVED
    OPEN --> IGNORED
    ACKNOWLEDGED --> RESOLVED
    ACKNOWLEDGED --> IGNORED
```

Repeated failures for the same dataset, contract, and check update one active incident and increase its occurrence count. A resolved or ignored incident releases its deduplication key.

The quality result and outbox event commit together. The worker claims events with `FOR UPDATE SKIP LOCKED`, which lets separate worker processes claim different rows. Failed delivery retries with exponential delays of 1, 2, 4, and 8 seconds by default. Events that exceed their configured attempt count move to a dead letter table. Idempotency receipts prevent a retried event from creating duplicate incident effects.

## Performance and Analysis

The machine was Windows 11 build 26300, with CPU model `Intel64 Family 6 Model 154 Stepping 4, GenuineIntel`, 10 physical cores, 12 logical cores, and 7.73 GiB of RAM. Python was 3.12.10. PostgreSQL was 18.6 and ran as a native Windows service. The measured API also ran as a native process. Docker measurements were not measured because Docker Desktop pipe access was denied in this environment.

Each performance test discarded one warmup and kept five measured runs. The tables show median and the observed minimum and maximum. Inputs used a fixed seed and four columns. Generation time was excluded unless noted. The raw samples and exact method are in `docs/benchmarks/results.json`. Run the whole suite with `python benchmarks/run_all.py`.

### A. Quality Engine

The quality engine runs eight configured checks and scoring over an in memory pandas frame. Peak RSS includes the Python process, its libraries, and the input frame.

| Rows | Latency seconds, median [min, max] | Rows per second, median [min, max] | Peak RSS MiB, median [min, max] | Slowest check |
|---:|---:|---:|---:|---|
| 10,000 | 0.0145 [0.0130, 0.0344] | 687,772 [290,828, 766,307] | 88.7 [88.6, 88.9] | Type |
| 100,000 | 0.0983 [0.0798, 0.1202] | 1,016,991 [831,902, 1,253,676] | 96.4 [95.7, 98.4] | Duplicates |
| 1,000,000 | 1.1456 [0.8031, 1.6751] | 872,943 [596,991, 1,245,166] | 195.7 [194.7, 196.1] | Duplicates |

Per check latency is shown as median [minimum, maximum] seconds:

| Check | 10,000 rows | 100,000 rows | 1,000,000 rows |
|---|---:|---:|---:|
| Schema | 0.00005 [0.00005, 0.00012] | 0.00006 [0.00005, 0.00016] | 0.00005 [0.00004, 0.00011] |
| Type | 0.00483 [0.00350, 0.01170] | 0.03026 [0.02556, 0.04483] | 0.45194 [0.23308, 0.46546] |
| Missingness | 0.00128 [0.00066, 0.00244] | 0.00651 [0.00453, 0.00746] | 0.07452 [0.03588, 0.08103] |
| Range | 0.00068 [0.00040, 0.00126] | 0.00176 [0.00105, 0.00317] | 0.01612 [0.00658, 0.02054] |
| Categorical | 0.00175 [0.00147, 0.00240] | 0.01389 [0.01005, 0.01611] | 0.18720 [0.11092, 0.21886] |
| Duplicates | 0.00297 [0.00266, 0.00330] | 0.03076 [0.02590, 0.03895] | 0.62296 [0.43072, 0.72669] |
| Uniqueness | 0.00001 [0.00001, 0.00002] | 0.00003 [0.00002, 0.00004] | 0.00009 [0.00006, 0.00013] |
| Row count | 0.00001 [0.00001, 0.00001] | 0.00001 [0.00001, 0.00002] | 0.00004 [0.00003, 0.00006] |

Latency grew 78.8 times while row count grew 100 times. This is close to linear growth for this input and machine. Duplicate detection was the slowest check at the two larger sizes; type checking led at the smallest size.

### B. Data Loading

The CSV and Parquet files were written before timing. Each read loaded the same generated four column frame.

| Rows | CSV read seconds, median [min, max] | Parquet read seconds, median [min, max] |
|---:|---:|---:|
| 10,000 | 0.02583 [0.01535, 0.04611] | 0.00485 [0.00421, 0.00643] |
| 100,000 | 0.09389 [0.09266, 0.10165] | 0.02143 [0.01932, 0.02431] |
| 1,000,000 | 0.83745 [0.67713, 0.88501] | 0.12805 [0.11819, 0.13824] |

Parquet reads were faster than CSV reads at each measured size. The result covers local file reads only, and excludes file creation.

### C. Drift Detection

The test frame used three numeric columns for PSI and KS, plus one categorical column for Jensen Shannon. Timings cover each metric calculation over those columns.

| Rows per frame | PSI seconds, median [min, max] | KS seconds, median [min, max] | Jensen Shannon seconds, median [min, max] |
|---:|---:|---:|---:|
| 10,000 | 0.00184 [0.00173, 0.00323] | 0.00623 [0.00596, 0.00779] | 0.00615 [0.00585, 0.00684] |
| 100,000 | 0.01258 [0.01190, 0.01340] | 0.09778 [0.09733, 0.09961] | 0.06010 [0.05901, 0.06148] |
| 1,000,000 | 0.14801 [0.14322, 0.16465] | 0.95110 [0.93217, 1.00762] | 0.63482 [0.62432, 0.64333] |

KS took the most time at each size in this comparison. Each metric has a different statistical job, so the timings do not imply that one can replace another.

### D. API Quality Gate

This test uploaded a CSV and called the real API quality gate against `datagate_test`. The table reports total time plus upload and gate time. The API does not expose separate timing for loading, individual checks, scoring, or database persistence, so those internal stages were not measured.

| Rows | Total seconds, median [min, max] | Upload seconds, median [min, max] | Gate seconds, median [min, max] |
|---:|---:|---:|---:|
| 10,000 | 0.22858 [0.21605, 0.27470] | 0.04764 [0.04294, 0.06026] | 0.17612 [0.16956, 0.23163] |
| 100,000 | 0.98764 [0.79148, 1.11747] | 0.16848 [0.13662, 0.18641] | 0.83392 [0.65398, 0.94891] |
| 1,000,000 | 9.15324 [7.58911, 10.01997] | 1.31194 [0.99726, 1.48759] | 7.74512 [6.59177, 8.71151] |

The gate path took most of the measured time at each size. Total time grew 40.0 times from 10,000 rows to 1,000,000 rows, with file upload and gate evaluation included.

### E. API Load Test

Each test ran for 30 seconds after a discarded warmup. `GET /health` and `POST /pipeline/quality-gate` were tested at three concurrency levels. Latencies are milliseconds. Every value is median [minimum, maximum] across the five runs.

| Endpoint | Concurrency | Requests per second | p50 ms | p95 ms | p99 ms | Error rate |
|---|---:|---:|---:|---:|---:|---:|
| `/health` | 1 | 155.77 [139.63, 166.60] | 5.60 [5.19, 6.06] | 12.11 [11.34, 14.32] | 18.21 [15.03, 21.05] | 0 percent [0, 0] |
| `/health` | 5 | 268.83 [198.87, 339.27] | 17.66 [12.69, 20.60] | 32.75 [26.98, 40.54] | 43.49 [37.24, 56.01] | 0 percent [0, 0] |
| `/health` | 20 | 273.47 [230.07, 284.77] | 35.85 [34.66, 44.08] | 246.32 [236.45, 285.32] | 408.09 [389.53, 504.56] | 0 percent [0, 0] |
| `/pipeline/quality-gate` | 1 | 33.93 [21.43, 35.47] | 28.61 [27.81, 44.19] | 33.67 [30.27, 66.63] | 38.62 [32.73, 80.56] | 0 percent [0, 0] |
| `/pipeline/quality-gate` | 5 | 40.50 [37.43, 41.10] | 122.50 [119.38, 126.67] | 151.55 [150.66, 187.86] | 184.66 [176.37, 244.14] | 0 percent [0, 0] |
| `/pipeline/quality-gate` | 20 | 34.30 [34.03, 34.53] | 589.75 [584.65, 592.63] | 754.11 [746.54, 764.73] | 815.95 [804.89, 828.75] | 0 percent [0, 0] |

The API returned no errors in these local runs. Higher concurrency increased gate latency while throughput stayed near the same range, which shows database and check work can limit parallel requests on this machine.

### F. Worker Throughput

The worker processed batches of 1,000 PostgreSQL outbox events with a no op success handler. A separate failing event used five configured attempts and exponential delays.

| Measurement | Median | Minimum | Maximum |
|---|---:|---:|---:|
| Successful events per second | 241.18 | 239.42 | 248.65 |
| Seconds to dead letter a permanent failure | 15.082 | 15.076 | 15.089 |

The measured retry delays were 1, 2, 4, and 8 seconds. Their total explains the measured time before the fifth failed attempt moved the event to the dead letter table.

### G. Scaling Analysis

The quality engine processed 1,000,000 rows in a median of 1.1456 seconds and used 195.7 MiB peak RSS. The measured RSS increase from the 10,000 row frame to the 1,000,000 row frame was 107.0 MiB, or 108.1 MiB per additional million rows over that baseline. Peak RSS includes the interpreter and libraries.

Latency grew close to linearly for the in memory checks. Duplicate detection was the largest measured quality check at 100,000 and 1,000,000 rows. The API gate time was the largest measured stage at every size, but the code does not split its internal work into load, checks, scoring, and database persistence timings.

### H. Statistical Analysis

The fixture table uses the checked in deterministic data generator and the default quality weights. “Checks fired” lists each non passing quality check.

| Fixture | Rows | Score | Decision | Checks fired |
|---|---:|---:|---|---|
| `normal` | 2,000 | 100 | PASS | None |
| `missing_values` | 2,000 | 80 | BLOCK | Missingness FAIL |
| `schema_changed` | 2,000 | 95 | BLOCK | Schema FAIL |
| `invalid_ranges` | 2,000 | 80 | BLOCK | Range FAIL |
| `duplicates` | 2,080 | 95 | BLOCK | Duplicates FAIL |
| `distribution_shift` | 2,000 | 100 | PASS | None in quality checks |
| `corrupted` | 2,000 | 50 | BLOCK | Missingness FAIL, range FAIL, categorical WARN |

The normal versus normal drift check flagged none of its four columns. The normal versus distribution shift comparison detected drift in age and income; country and target stayed stable. The quality fixture score alone does not include a reference comparison, so `distribution_shift` passed its data quality checks.

| KS experiment rows per sample | KS p value | KS statistic | PSI | Effect size at least 0.10 | Drift decision |
|---:|---:|---:|---:|---|---|
| 100 | 1.000 | 0.04000 | 0.01587 | No | No |
| 1,000 | 0.994 | 0.01900 | 0.00263 | No | No |
| 10,000 | 0.376 | 0.01290 | 0.00208 | No | No |
| 100,000 | 0.0000101 | 0.01104 | 0.00205 | No | No |

At 100,000 rows the KS p value was small even though the statistic stayed below the 0.10 effect size threshold and PSI stayed near 0.002. This is why the KS rule uses both statistical significance and effect size.

The hand calculated PSI matched an independent implementation exactly on the shifted income sample, with an absolute difference of 0. The local KS statistic and p value matched the SciPy cross check, also with absolute differences of 0. Evidently reported drift share 0.50; the local flagged share was 0.50, with an absolute difference of 0. Evidently uses its own preset comparison method, so this is a dataset level cross check rather than a direct PSI comparison.

### I. ML Demo

The sklearn demo used fixed fixture files and a fixed split seed.

| Run | Accuracy or decision |
|---|---:|
| Healthy model on clean holdout | 0.725 accuracy |
| Healthy model on corrupted data | 0.569 accuracy |
| Model trained on corrupted data on clean holdout | 0.522 accuracy |
| Corrupted data quality gate | BLOCK with score 50.00 |

The model trained on healthy data lost accuracy on corrupted inputs. The gate blocked the corrupted fixture before the gated training path could proceed.

### J. Test Coverage

Pytest collected 88 tests. The test tree has 3 worker resilience tests. Coverage percentage was not measured because `pytest-cov` is not installed in the current virtual environment. It is declared as a development dependency in `pyproject.toml`.

These results describe one Windows machine, native PostgreSQL, and a local API process. Results will differ on other hardware, with other database settings, and under network load.

## Reliability

The resilience tests cover these failure cases:

1. `test_crash_after_incident_commit_recovers_without_duplicate_effects` simulates a worker that dies after saving an incident but before acknowledging the event. The next claim completes the event without adding another incident.
2. `test_repeated_worker_deaths_exhaust_lease_attempts_into_dead_letter` verifies that an expired event reaches the dead letter table after its configured attempt limit.
3. `test_blocked_gate_outbox_worker_creates_queryable_incident` sends a blocked run through the outbox and checks that an incident can be read from the API.

## Design Decisions

| Decision | Reason |
|---|---|
| `ADR-001` Modular monolith | One API and one worker keep the deployment model small. |
| `ADR-002` Pure quality and drift libraries | Statistical logic stays independent of web, storage, and database code. |
| `ADR-003` YAML contracts in Git | Contract changes can be reviewed and versioned as source. |
| `ADR-004` PostgreSQL outbox | Quality results and events commit atomically, with recoverable queue claims. |
| `ADR-005` Infrastructure interfaces | Local and cloud adapters fit the same application contracts. |
| `ADR-006` Transparent weighted score | Operators can inspect every check and its points. |
| `ADR-007` Configured thresholds | Rules and weights can change without hiding values in code. |
| `ADR-008` Significance plus effect size | Large samples alone should not turn tiny changes into actionable drift. |
| `ADR-009` Defer Polars and DuckDB | The measured pandas workload gives a baseline, and candidate engines have not been measured. |

## Cloud Deployment

Terraform in `infrastructure/terraform/environments/dev` defines a VPC, public and private subnets, an ALB, private RDS PostgreSQL, S3, ECR, ECS with Fargate, IAM roles, and Secrets Manager values for database and JWT secrets. The GitHub Actions release workflow uses OIDC and requires manual dispatch plus environment approval.

Terraform configuration was validated and was not applied. Monthly cost was not measured. No pricing query or cloud resource creation was performed for this README. Review the AWS pricing calculator for the selected region and account before deployment. The stack includes hourly services, so cost depends on the running task count, region, traffic, storage, and retention.

| Resource | Monthly cost |
|---|---|
| NAT gateway and public address | Not measured |
| Application load balancer | Not measured |
| ECS tasks | Not measured |
| PostgreSQL database | Not measured |
| S3 storage | Not measured |
| ECR image storage | Not measured |
| Secrets Manager | Not measured |

## Project Layout

| Path | Purpose |
|---|---|
| `backend/app` | API, quality and drift libraries, persistence, events, incidents, and adapters |
| `backend/tests` | Unit, integration, and resilience tests |
| `frontend` | React and TypeScript dashboard |
| `contracts` | Versioned YAML data contracts |
| `datasets` | Deterministic fixtures and fixture generation |
| `examples` | ML and dashboard demonstrations |
| `benchmarks` | Reproducible performance measurement harness |
| `infrastructure` | Compose monitoring and Terraform cloud configuration |
| `docs` | Roadmap, state, decisions, demo steps, and benchmark results |
| `scripts` | Admin creation, benchmark reporting, and README checks |

## Limitations and Future Work

The quality engine loads each dataset into memory. Measurements cover one machine and local PostgreSQL. The benchmark suite does not measure a cloud deployment or candidate dataframe engines. Cloud monthly cost was not measured. Future work can add representative cloud measurements, more notification adapters, and a measured comparison of alternative dataframe engines.

## Tests and Benchmarks

Run lint and tests from the repository root:

```powershell
ruff check .
ruff format --check .
pytest -q --basetemp=.pytest-tmp
```

Install the optional development tools with `python -m pip install -e ".[dev]"`. Run all benchmark measurements with `python benchmarks/run_all.py`. The benchmark requires native PostgreSQL and the `datagate_test` database. It records raw samples in `docs/benchmarks/results.json`. Run the prose rules checker with `python scripts/check_readme.py`.

## License

No license is specified. The repository has no `LICENSE` file.
