# DevOps Project – Status

**Last updated:** 29 Dec – all tasks built, demo pipeline rehearsed · **Next:** presentation, then teardown
**Repo:** `GalPahima/devops-project-biu` (public) · **Image:** `galpah/devops_bar-ilan` · **AWS region:** `us-east-1`
**Goal:** FastAPI app (investment simulator and the course's books API) → GitHub Actions CI/CD → Docker Hub → AWS EKS (staging → production).

Legend: ✅ done · 🟡 in progress · ⬜ not started

---

## Summary

| Phase | Tasks | Status |
|---|---|---|
| 0. Prepare | Accounts, tools, budget | ✅ Done (AWS leaked-key deletion confirmed) |
| A. Skeleton | 1–3 | ✅ Done |
| B. First delivery | 4–6 | ✅ Done |
| C. Hardening | 7–10 | ✅ Done |
| D. Clean up + present | 11 | 🟡 Ready to present; teardown afterwards |

---

## Approved design decisions

| # | Topic | Decision |
|---|---|---|
| 1 | Storage | In-memory behind `Storage` interface → PostgreSQL (`asyncpg`) in Task 8 |
| 2 | Postgres on EKS | One pod in-cluster, no persistent disk |
| 3 | Server | `uvicorn`, 1 worker per container, scale via replicas |
| 4 | Docker Hub | Public repo |
| 5 | Image tags | Git SHA only, no `latest` |
| 6 | Build cache | `docker/build-push-action` + GitHub cache |
| 7–8 | Image passing | Job output (merge) / artifact (PR, no push) |
| 9–10 | IaC | Terraform, S3 state, `terraform-aws-modules/eks` |
| 11 | Region | us-east-1 |
| 12 | Deploy | kustomize image override + `kubectl rollout status` |
| 13 | Coverage | ≥ 90% |
| 14 | Python matrix | 3.12, 3.13 |
| 15 | Local checks | pre-commit (ruff, mypy) |
| 16–17 | Scanning | Bandit + CodeQL (report), GitHub secret scanning + push protection |
| 18 | Required checks | lint, unit-tests, image-build, integration-tests, Trivy (high/critical), pip-audit, dependency review |
| 19–21 | Environments | Staging = 2nd namespace; production gate = manual reviewer; rollback via `workflow_dispatch` |
| 22–23 | Skipped | EC2, Slack |
| 29 | Database use | PostgreSQL keeps saved comparisons as well as books; S3 keeps only the price file |
| 28 | Live diagram | The app polls GitHub with a token that has no permissions; nothing is pushed to it |
| 27 | Terraform split | `infra/bootstrap` is free and stays; `infra/cluster` is paid and goes at night (`scripts/lab.sh`) |
| 26 | Monitoring | The app sends metrics to CloudWatch; one dashboard, two alarms, no agent |
| 25 | Price data | One CSV on a private S3 bucket, read once at startup with EKS Pod Identity |
| 24 | Merge gate (new) | 0 required approvals + required `approve` check (see Task 3) |

---

## Phase 0 – Prepare ✅

- [x] GitHub repo `devops-project-biu` – public
- [x] Docker Hub repo `galpah/devops_bar-ilan` – public
- [x] AWS IAM user `gal-admin` (not root), MFA on root
- [x] AWS budget alert $20/month
- [x] WSL Ubuntu 24.04: Python 3.12.3, Docker 29.1.3, AWS CLI 2.43.2, Terraform 1.17.3, kubectl 1.37.0, gh 2.45.0
- [x] `aws sts get-caller-identity` → `user/gal-admin`
- [x] GitHub SSH key `WSL-GalP-devops` (`~/.ssh/id_ed25519_github`) – `ssh -T` OK
- [x] git identity set

**Open**
- [x] User confirmed the previously exposed AWS access key was deleted.
- [ ] Rotate the current AWS key again in Phase D
- [x] Local AWS CLI credentials restored for `gal-admin` (AWS profile `tf`).

---

## Phase A – Skeleton ✅

### Task 1 – FastAPI app ✅
- `app/models.py` (Pydantic), `app/storage.py` (`Storage` Protocol + `InMemoryStorage`), `app/main.py` (`Annotated` `StorageDep`)
- Endpoints: `GET /healthz`, `GET/POST /books`, `GET/PUT/DELETE /books/{id}`; `year` field and `Location` header added in 1.0.0
- 10 unit tests, coverage 98%, ruff + mypy (strict) clean
- Fixed: ruff B008 → `Annotated[..., Depends()]`
- Fixed: `.venv`/cache files were tracked → untracked, `.gitignore` corrected

### Task 2 – Workflows ✅ (PR #4)
- `ci-checks.yml` – reusable: lint → unit-tests (3.12, 3.13)
- `branch.yml` (push ≠ main), `pr.yml` (PR → main), `merge.yml` (push to main, placeholders)
- Proven: planted lint error turns run red; concurrency cancels older runs

### Task 3 – Protect main + pr-reviewer ✅ (PR #7, #11)
- [x] GitHub App `pr-reviewer-galpahima` + secrets `REVIEWER_APP_ID`, `REVIEWER_APP_PRIVATE_KEY`
- [x] `approve` job in `pr.yml` (runs after all jobs pass)
- [x] Auto-merge enabled on repo
- [x] Proof 1: direct push to `main` **refused** (GH013)
- [x] Proof 2: red PR #8 and #12 **blocked**
- [x] Proof 3: green PR #11 – 10/10 checks, `approve` ✓, merged

**Final gate – ruleset `protect-main` (id 28692654)**
- No delete, no force-push, PR required, branch must be up to date
- Required approvals = **0**
- Required checks: `checks / lint`, `checks / unit-tests (3.12)`, `checks / unit-tests (3.13)`, `integration-tests`, `security`, **`approve`**
- `approve` runs only after every job passes, so it is the gate; the bot's review is a visible record
- Why: the bot's approval was never counted toward "1 required approval" (`REVIEW_REQUIRED`)

**Issues hit and fixed**
- `pr.yml` invalid YAML (approve job indentation) → runs showed 0s + file path as name
- PR #10 closed unmerged → the fix never reached `main`; added it to PR #11
- Auto-merge disabled by default → enabled

**Open (low priority)**
- [x] Set app **Contents** back to **Read-only**
- [x] Verify `tests/unit/.gitignore` is gone: `git ls-files tests/unit`

---

## Phase B – First delivery ✅

### Task 4 – Dockerfile + Docker Hub ✅
- [x] Multi-stage `Dockerfile` using Python 3.12 slim, non-root user, `.dockerignore`
- [x] `pr.yml` image-build: Buildx build only, export and upload image artifact (1-day retention)
- [x] `merge.yml` image-push: authenticate with GitHub secrets and push `galpah/devops_bar-ilan:<sha>`; expose image ref as a job output
- [x] GitHub Actions secrets `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` are configured (names verified; values not read)
- [x] PR #14: Buildx image build and artifact upload passed; lint, unit tests (3.12/3.13), required placeholder jobs, and `approve` passed
- [x] After merge, verify the SHA tag exists on Docker Hub

**Note:** local Docker has no Buildx plugin, so Buildx builds run in GitHub Actions.

### Task 5 – AWS OIDC + Terraform bootstrap
- [x] `infra/bootstrap/`: S3 state bucket, GitHub OIDC provider, IAM role (trusts `main`, `staging` and `production` of `repo:GalPahima@209506277/devops-project-biu@1482428822`)
- [x] `AWS_ROLE_ARN` in GitHub; no AWS keys in GitHub

### Task 6 – EKS + deploy
- [x] `infra/cluster/`: VPC + EKS (create/destroy per session)
- [x] `deploy/` kustomize base: Deployment, Service (LoadBalancer), probes on `/healthz`
- [x] `merge.yml` deploy + smoke-test (`/healthz`, then create, read and delete a book)
- Done when: a merge changes the live API

---

## Phase C – Hardening ✅

- [x] **Task 7** – More unit tests, pre-commit hooks
- [x] **Task 8** – PostgreSQL storage (`asyncpg`), integration tests on image + Postgres
- [x] **Task 9** – Trivy, pip-audit, Bandit, CodeQL, dependency review, secret scanning; pin dependencies
- [x] **Task 10** – Staging → production (GitHub environment, manual approval) + rollback workflow
  - OIDC trust must also allow `environment:staging` / `environment:production`

---

## Phase D – Clean up + present ⬜

- [ ] Delete LoadBalancer Service **before** `terraform destroy`
- [ ] `terraform destroy` cluster; verify AWS bill shows nothing running
- [ ] Rotate / delete AWS access keys
- [ ] 5-minute demo: issue → branch → PR → checks → approve → merge → live change → blocked vulnerability → rollback

### Web app (1.0.0)
- [x] Paper Edge page at `/`: shelf (books CRUD) and backtest bench (`/strategies`, `/backtest`), running release from `/info`
- [x] Dependabot version updates (`.github/dependabot.yml`)
- [ ] Merge, then check staging and production

### Investment simulator (2.0.0)
- [x] Page compares all at once, monthly and a simple mix on real 2020–2025 prices; replaces the simulated backtest and the bookshelf
- [x] Books API kept: Task 1 of the course requires it
- [x] Architecture diagram at `/static/architecture.html`, talk in `docs/presentation.md`

### Task 11 – Presentation 🟡
- [x] Demo pipeline rehearsed: merge → approve → live change → production rollback → restore (rollback done 3m21s after merge start)
- [x] Demo PR #22 (vulnerable dependency) open and blocked by `security` – never merge it
- [x] README delivery flow, endpoints, local run, cluster creation/destruction, and rollback documented

---

## Lessons learned (for the presentation)

- Never paste secrets in chat or logs; rotate anything exposed.
- Work as a normal user, not root.
- Use `<<'EOF'` / single quotes when text contains `!` or `${{ }}`.
- Always branch from an updated `main`; a failed `&&` stops the rest of the chain.
- A run with **0s** and the file path as its name = invalid workflow YAML. Validate locally:
  `python3 -c "import yaml; yaml.safe_load(open('.github/workflows/pr.yml'))"`
- A protected branch can lock in a broken pipeline: the fix must come through a PR, whose own workflow copy runs.
- Working solo, a required **check** is a more reliable gate than a bot **approval**.
- `gh pr merge --auto` avoids merge-timing races.
- Budget alert = alarm, not a kill switch.
