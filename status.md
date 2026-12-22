# DevOps Project – Status

**Repo:** `GalPahima/devops-project-biu` (public) · **Image:** `galpah/devops_bar-ilan` · **AWS region:** `us-east-1`
**Goal:** FastAPI reading-list API → GitHub Actions CI/CD → Docker Hub → AWS EKS (staging → production).

Legend: ✅ done · 🟡 in progress / blocked · ⬜ not started

---

## Summary

| Phase | Tasks | Status |
|---|---|---|
| 0. Prepare | Accounts, tools, budget | ✅ Done |
| A. Skeleton | 1–3 | 🟡 Task 3 blocked (bot approval not counted) |
| B. First delivery | 4–6 | ⬜ |
| C. Hardening | 7–10 | ⬜ |
| D. Clean up + present | 11 | ⬜ |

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

**Open items**
- [ ] Confirm old leaked access key `AKIA3FLD…` is **deleted** (`aws iam list-access-keys --user-name gal-admin`)
- [ ] Rotate current AWS key again in Phase D

---

## Phase A – Skeleton

### Task 1 – FastAPI app ✅ (merged, closes #1)
- `app/models.py` (Pydantic), `app/storage.py` (`Storage` Protocol + `InMemoryStorage`), `app/main.py` (`Annotated` `StorageDep`)
- Endpoints: `GET /health`, `GET/POST /books`, `GET/DELETE /books/{id}`
- 10 unit tests, coverage 98%, ruff + mypy (strict) clean
- Fixed: ruff B008 → `Annotated[..., Depends()]`
- Fixed: `.venv`/cache files were tracked → untracked, `.gitignore` corrected

### Task 2 – Workflows ✅ (merged PR #4)
- `ci-checks.yml` (reusable: lint → unit-tests 3.12/3.13)
- `branch.yml` (push ≠ main), `pr.yml` (PR → main), `merge.yml` (push to main, placeholders)
- Proven: planted lint error turns run red; concurrency cancels old runs

### Task 3 – Protect main + pr-reviewer 🟡
Done:
- [x] GitHub App `pr-reviewer-galpahima` created, installed on repo
- [x] Secrets `REVIEWER_APP_ID`, `REVIEWER_APP_PRIVATE_KEY`
- [x] `approve` job in `pr.yml` (fixed YAML indentation bug)
- [x] Ruleset `protect-main` (id 28692654): no delete, no force-push, PR + 1 approval, required checks, up-to-date branch
- [x] Proof 1: direct push to main **refused** (GH013)
- [x] Proof 2: red PR **cannot merge**
- [x] All 10 checks green on PR #10, bot posted approval

Blocked:
- [ ] Proof 3: green PR merges → PR #10 shows `BLOCKED / REVIEW_REQUIRED`
  - Cause: app had **Contents: Read-only**; approvals count only from reviewers with write access
  - Action: Contents = **Read and write** → **Accept new permissions** on installation → `gh pr reopen 10` → rerun `pr.yml` → check `CLEAN / APPROVED` → merge
  - Fallback if still blocked: ruleset required approvals = **0**, add `approve` as required check
- [ ] Remove `tests/unit/.gitignore` (verify it was removed in PR #7)

---

## Phase B – First delivery ⬜

### Task 4 – Dockerfile + Docker Hub
- [ ] Multi-stage `Dockerfile`, non-root user, `/health` healthcheck, `.dockerignore`
- [ ] `pr.yml` image-build: build only, upload as artifact
- [ ] `merge.yml` image-push: push `galpah/devops_bar-ilan:<sha>`
- [ ] Docker Hub access token → secrets `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN`

### Task 5 – AWS OIDC + Terraform bootstrap
- [ ] `infra/bootstrap/`: S3 state bucket, GitHub OIDC provider, IAM role (trust: `repo:GalPahima/devops-project-biu:ref:refs/heads/main`)
- [ ] Secret/variable `AWS_ROLE_ARN`; no AWS keys in GitHub

### Task 6 – EKS + deploy
- [ ] `infra/cluster/`: VPC + EKS (create/destroy per session)
- [ ] `deploy/` kustomize base: Deployment, Service (LoadBalancer), probes on `/health`
- [ ] `merge.yml` deploy + smoke-test (`curl /health`)
- Done when: a merge changes the live API

---

## Phase C – Hardening ⬜

- [ ] **Task 7** – More unit tests, pre-commit hooks
- [ ] **Task 8** – PostgreSQL storage (`asyncpg`), integration tests against image + Postgres
- [ ] **Task 9** – Security: Trivy, pip-audit, Bandit, CodeQL, dependency review, secret scanning; pin dependency versions
- [ ] **Task 10** – Staging namespace → production (GitHub environment, manual approval); rollback workflow
  - Note: OIDC trust must also allow `environment:production` / `environment:staging`

---

## Phase D – Clean up + present ⬜

- [ ] Delete LoadBalancer Service **before** `terraform destroy` (avoids hang)
- [ ] `terraform destroy` cluster; verify nothing running in AWS bill
- [ ] Rotate / delete AWS access keys
- [ ] 5-minute demo script: issue → branch → PR → bot review → merge → live change → blocked vulnerability → rollback

---

## Lessons learned (for the presentation)

- Never paste secrets in chat/terminal logs; rotate if exposed.
- Work as a normal user, not root (`~/.aws` belongs to the user).
- Use `<<'EOF'` / single quotes when text contains `!` or `${{ }}`.
- Always branch from updated `main`; a failed `&&` chain stops the rest.
- A workflow run with **0s** and file path as name = invalid YAML. Validate locally:
  `python3 -c "import yaml; yaml.safe_load(open('.github/workflows/pr.yml'))"`
- A review counts for branch protection only if the reviewer has write access.
- Budget alert = alarm, not a kill switch.
