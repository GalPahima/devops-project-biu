# DevOps Project - Paper Edge

Paper Edge compares three simple ways to invest the same amount, on real prices from 2020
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

## Price data

`scripts/fetch_prices.py` downloads the prices once and writes `data/prices.csv`: daily prices of
funds that track each market (SPY, QQQ, URTH, ITA, XLF and XLE), with dividends included. The file
is not in git or in the image. The app reads it from `PRICES_URI` once at startup, and does not
start without it. The bucket and its read-only role are in `infra/cluster/prices.tf`.

```bash
python scripts/fetch_prices.py
aws s3 cp data/prices.csv s3://devops-biu-prices-galpahima/prices.csv
```

To offer another market, add it to `ASSETS` in `app/simulator.py`. Energy is already in the file.

The page is plain HTML, CSS and JavaScript in `app/static`, with no build step. It uses
the [Archivo](https://github.com/Omnibus-Type/Archivo) font under the SIL Open Font License.

The application listens on port `8000`.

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

## AWS cluster

Set the AWS profile for AWS CLI, Terraform, and kubectl commands:

```bash
export AWS_PROFILE=tf
```

Create the cluster and namespaces:

```bash
cd infra/bootstrap
terraform init
terraform fmt
terraform validate
terraform apply -auto-approve

cd ../cluster
BUCKET=$(terraform -chdir=../bootstrap output -raw state_bucket)
terraform init -backend-config="bucket=$BUCKET"
terraform fmt
terraform validate
terraform apply -auto-approve

aws eks update-kubeconfig --name devops-biu --region us-east-1
kubectl create namespace staging
kubectl create namespace production
for NS in staging production; do
  PW=$(openssl rand -hex 16)
  kubectl create secret generic db -n $NS \
    --from-literal=password=$PW \
    --from-literal=url=postgresql://postgres:$PW@postgres:5432/books
done
aws s3 cp ../../data/prices.csv s3://devops-biu-prices-galpahima/prices.csv
kubectl get nodes
```

The cluster is `devops-biu`, Kubernetes `1.36`, in `us-east-1`.

Destroy the cluster only after deleting the load balancer Services:

```bash
kubectl delete svc api -n staging
kubectl delete svc api -n production
cd infra/cluster
terraform destroy -auto-approve
```

## Rollback

The rollback workflow accepts `staging` or `production` and an existing full Git
SHA already published on Docker Hub. It applies the manifests from that same commit.

```bash
gh workflow run rollback.yml \
  -f environment=production \
  -f image_tag=<previous-full-git-sha>
```

Approve the production deployment in GitHub Actions if the workflow pauses.
