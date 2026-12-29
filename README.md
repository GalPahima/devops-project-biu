# DevOps Project - Hindsight

Hindsight compares three simple ways to invest the same amount, on real prices from 2020
to 2025: all at once, every month, or in a simple mix of markets. It is a FastAPI application
with CI/CD from GitHub Actions to Docker Hub and AWS EKS. Deployments use separate `staging`
and `production` namespaces, and the production deployment requires manual approval.

The interactive architecture diagram is served at `/static/architecture.html`, and the talk is
outlined in [docs/presentation.md](docs/presentation.md).

## API

The web page is at `/`, and interactive API documentation at `/docs`.

| Method | Path | Description |
|---|---|---|
| `GET` | `/healthz` | Health check (`/health` still answers, for older manifests) |
| `GET` | `/info` | Version, commit, environment, pod, and where the prices came from |
| `GET` | `/assets` | List the markets on offer |
| `GET` | `/simulate` | Compare the three strategies for one market, period and amount |
| `GET` | `/comparisons` | List the 12 latest saved comparisons |
| `POST` | `/comparisons` | Save a comparison |
| `DELETE` | `/comparisons/{id}` | Delete a saved comparison |
| `GET` | `/live` | What the pipeline is doing now, and the commit in each environment |
| `GET` | `/books` | List books |
| `POST` | `/books` | Create a book |
| `GET` | `/books/{id}` | Get a book |
| `PUT` | `/books/{id}` | Replace a book |
| `DELETE` | `/books/{id}` | Delete a book |

The course requires the `/books` API. It is not shown on the web page. A book has a `title`,
an `author`, an optional `year` (0 to the current year) and `read`.

The simulator gives every strategy the same total amount. The monthly one splits it into equal
parts, bought on the first trading day of each month, and the money still waiting earns no
interest. The mix is split equally between S&P 500, Nasdaq-100 and World, and is not rebalanced.

## Where data is kept

- **Amazon S3** holds the prices: one file that never changes, read once at startup.
- **PostgreSQL** holds what people change while they use the app: saved comparisons, and books.
  Anyone can save or delete a comparison. No names or free text are stored.

## Price data

`scripts/fetch_prices.py` downloads the prices once and writes `data/prices.csv`: daily prices of
funds that track each market (SPY, QQQ, URTH, ITA, XLF and XLE), with dividends included. The file
is not in git or in the image. The app reads it from `PRICES_URI` once at startup, and does not
start without it. The bucket and the app's role are in `infra/bootstrap/app.tf`.

```bash
python scripts/fetch_prices.py
aws s3 cp data/prices.csv s3://devops-biu-prices-galpahima/prices.csv
```

To offer another market, add it to `ASSETS` in `app/simulator.py`. Energy is already in the file.

The page is plain HTML, CSS and JavaScript in `app/static`, with no build step. It uses
the [Archivo](https://github.com/Omnibus-Type/Archivo) font under the SIL Open Font License.

The application listens on port `8000`.

## Monitoring

| What | Covers |
|---|---|
| Kubernetes health checks | `/healthz` on every pod; a failing pod is taken out of service and restarted |
| Smoke test | Runs after every deployment |
| CloudWatch dashboard `hindsight` | Requests, server errors and response time, for each environment |
| CloudWatch alarms `hindsight-*` | Server errors, or an app that stopped reporting, in 2 of the last 3 minutes |
| Logs | `kubectl logs -n production -l app=api --prefix -f`; not kept after a pod is deleted |

The app sends its own metrics every 30 seconds (`app/metrics.py`) when `METRICS_NAMESPACE` is set.
Health checks are not counted. The alarms are red while the cluster is off, and they notify nobody.

## Live diagram

**Watch live** on `/static/architecture.html` shows the pipeline as it runs. The app asks GitHub
which jobs are running, and asks both environments which commit they run (`app/pipeline.py`).
Open app pages also reload by themselves a few seconds after a new version is deployed.

GitHub allows 60 calls an hour without a token, which is too few to follow a deployment. Create a
fine-grained token with **Public repositories** access and no other permissions, then run:

```bash
scripts/lab.sh token
```

## Delivery flow

```text
Pull Request
    |
    v
CI checks + security checks
    |
    v
pr-reviewer bot approval
    |
    v
Merge to main
    |
    v
Docker Hub image tagged with the full Git SHA
    |
    v
Staging namespace
    |
    v
Manual approval
    |
    v
Production namespace
```

Required checks and the bot approval gate prevent unreviewed or broken changes
from reaching `main`. Images are tagged only with the full Git SHA; `latest` is
not used.

## Run locally

Prerequisites: Python 3.12, Docker, and `pip`.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Run `python scripts/fetch_prices.py` once first, to create `data/prices.csv`. Then open
`http://localhost:8000`. Without `DATABASE_URL`, the app uses in-memory
storage. With `DATABASE_URL`, it uses PostgreSQL.

Run the local quality checks:

```bash
ruff format .
ruff check --fix .
mypy app
pytest tests/unit
pre-commit run --all-files
```

## AWS infrastructure

| Folder | Holds | Cost |
|---|---|---|
| `infra/bootstrap` | Terraform state bucket, price data, roles, dashboard, alarms | Free, or cents. Always on |
| `infra/cluster` | Network with its NAT gateway, EKS, servers | By the hour |

Kubernetes creates the two load balancers, which are also billed by the hour. The paid part costs
about $7 a day. Turn it on and off from WSL:

```bash
scripts/lab.sh up       # create the cluster, then deploy main to staging and production
scripts/lab.sh status   # pods, addresses, running version, alarms
scripts/lab.sh down     # delete everything that is billed by the hour
```

`up` deploys an image that already exists, so nothing is rebuilt. Production waits for approval in
GitHub Actions. The addresses change each time, and books are lost, because the database has no
permanent disk.

The first time only, create the free part. Its Terraform state stays on the computer that runs it:

```bash
export AWS_PROFILE=tf
terraform -chdir=infra/bootstrap init
terraform -chdir=infra/bootstrap apply
aws s3 cp data/prices.csv s3://devops-biu-prices-galpahima/prices.csv
```

To delete the project for good, run `scripts/lab.sh down`, empty the state bucket, and run
`terraform -chdir=infra/bootstrap destroy`.

## Rollback

The rollback workflow accepts `staging` or `production` and an existing full Git
SHA already published on Docker Hub. It applies the manifests from that same commit.

```bash
gh workflow run rollback.yml \
  -f environment=production \
  -f image_tag=<previous-full-git-sha>
```

Approve the production deployment in GitHub Actions if the workflow pauses.
