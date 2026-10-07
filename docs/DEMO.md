# Demo scenario (target for fixtures and the final demo)

Dataset: customer_data (columns: age, income, country, plus a binary target used by the demo model)

v1 (healthy): age 18-80, income nulls ~2%, country in {US, UK, IN}. Expected score ~97, status HEALTHY.

v2 (corrupted):
- income null rate 2% -> 46%
- age range 18-80 -> 18-500
- country mostly "unknown"
- noticeable distribution shift in numeric columns
Expected: Missingness CRITICAL, Range CRITICAL, Categorical WARN, Drift CRITICAL; score ~38; gate returns BLOCK.

v3 (fixed): back to healthy ranges; run passes; incident resolved.

ML demo (examples/ml_pipeline): train a scikit-learn model on v1 and record its metric. Retrain/evaluate on v2 without the gate to show the metric drop. With the gate, v2 is blocked and the model never trains on it.

## Incident event demo

Apply the current schema, then start the API and worker in separate terminals:

```powershell
python -m alembic upgrade head
uvicorn app.main:app --app-dir backend --reload --env-file .env
python -m app.workers.worker
```

With both processes running, execute `python examples/incidents/run_demo.py`. It registers a uniquely named dataset and contract, submits a range violation, receives BLOCK, and waits up to 30 seconds for the worker to create an incident. The records remain in the local database so they can be inspected at `GET /incidents`.

## Dashboard demo: healthy, corrupted, fixed

Set a 32-character `JWT_SECRET_KEY` in `.env`, apply migrations, create an operator account, then run the API and worker in separate PowerShell terminals from the repository root:

```powershell
python -m alembic upgrade head
python scripts/create_admin.py demo-admin
uvicorn app.main:app --app-dir backend --reload --env-file .env
python -m app.workers.worker
```

Load the three customer-data versions from a third terminal. Set `DATAGATE_USERNAME` and `DATAGATE_PASSWORD` to the operator account credentials before running the seeder. It logs in, registers its own dataset and versioned contract, submits `normal.csv`, `corrupted.csv`, then `normal.csv` again as v1/v2/v3. It waits for the worker to persist incidents from the BLOCK, then resolves them with an audited v3 transition.

```powershell
python examples/dashboard/seed_demo.py
```

Start the dashboard in another terminal and open `http://localhost:5173`:

```powershell
cd frontend
npm run dev
```

The overview, dataset detail, incident history, and contract source can all be opened from the left navigation and linked rows. Seeded records are retained in the local database; rerunning the seeder creates another uniquely named demo dataset.

## Container stack

With Docker Desktop running, `docker compose up --build` starts the isolated Postgres, migration job, API, worker, and frontend. The container database does not publish host port 5432 and does not read the host `.env` database URLs. Bootstrap an admin with `docker compose exec api python scripts/create_admin.py demo-admin`, then sign in at `http://localhost:5173`. To load data, pass the same account credentials to `docker compose exec -e DATAGATE_USERNAME=demo-admin -e DATAGATE_PASSWORD=... api python examples/dashboard/seed_demo.py`. Stop the stack with `docker compose down`. Add `--profile monitoring` to include Prometheus and Grafana.

## Reproducible benchmark

Run the full benchmark from an activated environment with native PostgreSQL available. The harness writes raw measurements to `docs/benchmarks/results.json` and restricts its API and worker database work to `datagate_test`:

```powershell
python benchmarks/run_all.py
```
# AWS Dev Infrastructure

The Terraform stack is in `infrastructure/terraform/environments/dev`. It creates a VPC, ALB, private PostgreSQL, S3 object bucket, ECR repository, ECS/Fargate API and worker, IAM roles, and two Secrets Manager secrets. It defaults to zero ECS tasks until a published image is ready. A single NAT gateway keeps the tasks private but is a significant fixed cost. The stack is for short-lived demos, not an always-on $50/month deployment.

Before the first run, install Terraform 1.6+ and AWS CLI v2, configure an AWS SSO profile with the documented deployment permissions, create a private encrypted/versioned S3 bucket for remote Terraform state, and choose a globally unique data bucket name. Use current-region pricing and budgets for your account.

```powershell
$env:AWS_PROFILE = "datagate-dev"
$region = "us-east-1"
$stateBucket = "your-precreated-terraform-state-bucket"
$dataBucket = "your-globally-unique-datagate-data-bucket"
$tf = "infrastructure/terraform/environments/dev"
terraform -chdir=$tf init `
  -backend-config="bucket=$stateBucket" `
  -backend-config="key=datagate/dev/terraform.tfstate" `
  -backend-config="region=$region" `
  -backend-config="use_lockfile=true"
terraform -chdir=$tf validate
terraform -chdir=$tf plan -var="bucket_name=$dataBucket" -var="deploy_services=false"
terraform -chdir=$tf apply -var="bucket_name=$dataBucket" -var="deploy_services=false"
terraform -chdir=$tf output -raw ecr_repository_url
```

Copy the ECR output to the GitHub repository variable `ECR_REPOSITORY_URI`; configure the remaining OIDC variables and protected `dev` environment as described in [cloud-deploy.md](cloud-deploy.md). Use **Actions > Publish and deploy dev > Run workflow** on `main`. After the build publishes the image and a reviewer approves, Terraform starts the API and worker. `terraform apply` is intentionally an owner-run command; agents must not apply infrastructure.

To tear down everything (including the RDS database and all versioned dataset objects), run this from the repository root. The script asks you to type `datagate-dev`; the separate remote Terraform state bucket is intentionally retained:

```powershell
.\scripts\terraform_destroy.ps1 -BucketName $dataBucket -StateBucket $stateBucket -Region $region
```

## Approximate monthly cost

Order-of-magnitude estimate for `us-east-1`, 730 hours/month, one small API task and worker task running continuously, 20 GB gp3 RDS storage, one NAT gateway, low traffic, and small logs/images. Taxes, transfer, data processing, snapshots beyond the included allowance, API calls, and current account credits are excluded. AWS prices vary by region and change; use the [AWS Pricing Calculator](https://calculator.aws/) before deployment.

| Resource | Assumption | Approx. USD/month |
|---|---|---:|
| NAT gateway + public IPv4 | One gateway always on; excludes processed data | $36.50 + $0.045/GB |
| Application Load Balancer | Base hourly charge, low LCU use, public IPv4 | $24-$32 |
| ECS/Fargate API + worker | Each 0.25 vCPU / 0.5 GiB, always on | ~$18 |
| RDS PostgreSQL | Single-AZ `db.t4g.micro`, 20 GB gp3 | ~$14-$20 |
| S3 dataset bucket | 20 GB Standard, low request volume | ~$0.46 |
| ECR | 1 GB of image layers | ~$0.10 |
| Secrets Manager | Two secrets, low read volume | ~$0.80 + API calls |
| CloudWatch Logs | At most 1 GB ingested | ~$0.50 |
| **Estimated total** | With NAT, all app resources running 24/7 | **About $95-$110/month** |

The owner budget recorded in `docs/STATE.md` is $50/month, below this always-on estimate. The NAT gateway is about $36.50/month before traffic and the ALB/RDS also continue billing with ECS at zero. Use the stack briefly and run the teardown script when finished; a low-cost always-on version needs a different networking/ingress design and an explicit architecture review.

Price references: [VPC/NAT pricing](https://aws.amazon.com/vpc/pricing/), [ALB pricing](https://aws.amazon.com/elasticloadbalancing/pricing/), [Fargate pricing](https://aws.amazon.com/fargate/pricing/), [RDS for PostgreSQL pricing](https://aws.amazon.com/rds/postgresql/pricing/), [Secrets Manager pricing](https://aws.amazon.com/secrets-manager/pricing/), and [CloudWatch pricing](https://aws.amazon.com/cloudwatch/pricing/). Region-specific RDS rates and public IPv4/LCU usage are the largest estimate uncertainties.
