# DevOps Project - Reading List API

This project is a FastAPI reading-list application with CI/CD from GitHub Actions
to Docker Hub and AWS EKS. Deployments use separate `staging` and `production`
namespaces, and the production deployment requires manual approval.

## API

Interactive API documentation is available at `/docs`.

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Health check |
| `GET` | `/books` | List books |
| `POST` | `/books` | Create a book |
| `GET` | `/books/{id}` | Get a book |
| `DELETE` | `/books/{id}` | Delete a book |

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

Open `http://localhost:8000/docs`. Without `DATABASE_URL`, the app uses in-memory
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
SHA already published on Docker Hub.

```bash
gh workflow run rollback.yml \
  -f environment=production \
  -f image_tag=<previous-full-git-sha>
```

Approve the production deployment in GitHub Actions if the workflow pauses.
