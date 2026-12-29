# Presentation outline (15 minutes)

Audience: mostly non-technical. One idea runs through the whole talk:
**a small change can travel from a laptop to production safely, in minutes, and be undone just as fast.**

| Time | Section | On screen | Pipeline in the background |
|---|---|---|---|
| 0:00–2:30 | Intro | The app | Merge change 1, then approve production |
| 2:30–5:30 | Architecture and stack | Diagram | Change 1 goes live |
| 5:30–9:30 | Live demo | App, editor, GitHub | Change 1 verified, change 2 pushed |
| 9:30–12:30 | Security | Diagram, PR #22 | Change 2 passes checks and reaches staging |
| 12:30–13:30 | Wrap-up | App | Approve and verify change 2 |
| 13:30–15:00 | Q&A | Diagram | |

Measured on earlier runs: pull request checks take about 3 minutes, and a merge reaches production
about 2 minutes later, plus the time you take to approve. A rollback takes about 1 minute.

## Before you start (30 minutes ahead)

- [ ] If the cluster was off overnight, run `scripts/lab.sh up` at least 90 minutes ahead and approve production.
- [ ] Run `scripts/lab.sh status`. Both environments answer, and both alarms say `OK`.
- [ ] Open tabs from the addresses it prints: production, staging, the diagram (`/static/architecture.html`).
      The addresses change every time the cluster is rebuilt, so do not use old bookmarks.
- [ ] In the diagram, press **Watch live**. Both environments should show a build number. If it does not follow
      the pipeline, run `scripts/lab.sh token` again.
- [ ] Put staging and production side by side. The label next to the name says which is which.
- [ ] Open PR #27, PR #22 (closed, its failed check is still visible), the Actions page and the CloudWatch dashboard `hindsight`.
- [ ] Check that PR #27 is green and up to date with `main`. If not, press **Update branch** and wait 3 minutes.
- [ ] In WSL, open `~/devops-project-biu` and run `. .venv/bin/activate`, or the commit in the live demo is refused
      because its checks cannot find their tools. Then run `git switch main` and `git pull`.
- [ ] Note the commit that is live now (bottom of the page). It is your rollback target.
- [ ] Open the backup recording, paused.

## 1. Intro (0:00–2:30)

1. Who you are, and what the project is: "The app answers a simple question. The pipeline behind it is the real project."
2. Show the app. S&P 500, 2020 to 2025: $10,000 invested at once became about $22,900. Invested monthly, it
   became about $16,500, but its biggest drop was half as deep.
3. **Trigger change 1.** Merge PR #27 and say: "I have just changed the product. We will see it live in a few minutes."
4. Before you leave this section, approve production in GitHub Actions.

Merges deploy one at a time. If change 1 is still waiting for approval, change 2 will wait behind it.

### Changes that are easy to see

| Change | What the audience sees | Files |
|---|---|---|
| **1. Add Energy** (PR #27, ready) | A sixth market card, a new headline, version 2.1.0 | `app/simulator.py`, `app/static/`, `app/main.py` |
| **2. Change the accent color** (do it live) | Every gold detail on the page changes color | One line in `app/static/style.css` |

Energy also has a story: it lost about a third in 2020, then gained more than half in 2021 and again in 2022.

## 2. Architecture and tech stack (2:30–5:30)

Click **Follow a deployment** in the diagram and use the right arrow key. One sentence per step.
Then press **Watch live**: change 1 is moving through the same picture for real.

| Part | Choice | Why |
|---|---|---|
| App | FastAPI, plain HTML and JavaScript | Checks its input, documents itself, and the page needs no build step |
| Data | One CSV file on Amazon S3 | The simplest store for a file that never changes |
| Database | PostgreSQL | Keeps the comparisons people save, so both copies of the app show the same list |
| Container | Docker | The same image runs in tests, staging and production |
| Registry | Docker Hub | Free, public, and any Kubernetes cluster can pull from it |
| Orchestrator | Kubernetes on Amazon EKS | Restarts failed pods, and replaces versions without downtime |
| CI/CD | GitHub Actions | Lives beside the code, and signs in to AWS without stored keys |
| Monitoring | Amazon CloudWatch | The app sends its own numbers, so the cluster runs nothing extra |
| Infrastructure | Terraform | The environment can be reviewed, rebuilt and deleted |

## 3. Live demo (5:30–9:30)

1. Show production. Energy is there, and the build number at the bottom has changed. The page reloaded by itself.
2. Make change 2 in the terminal:

   ```bash
   git switch main && git pull
   gh issue create --title "New accent color" --body "Live demo"      # note the number
   git switch -c feature/<number>-accent-color
   sed -i 's/--brass: #[0-9a-f]*/--brass: #7cc4ff/' app/static/style.css
   git commit -am "Change the accent color"
   git push -u origin HEAD
   gh pr create --title "New accent color" --body "Closes #<number>"
   gh pr merge --auto --merge
   ```

   `#7cc4ff` is blue and `#e0b152` is gold. If the page is already blue from a rehearsal, go back to gold.

3. Press **Watch live** in the diagram and walk through the stages as they turn green: lint, unit tests, image build,
   integration tests, security, approval.
4. Show the CloudWatch dashboard for a few seconds: requests rise as you use the app, and errors stay at zero.
5. "Nobody is allowed to skip this. I cannot push to main either." Move on to security while it runs.

## 4. Security (9:30–12:30)

Show PR #22: it adds a package with a known vulnerability, and the pipeline refuses it. Then cover the table.

| Topic | Good practice, and what this project does | Common mistake |
|---|---|---|
| Secrets | Kept in GitHub and Kubernetes secrets, with push protection on | Keys in code, chat or logs. Deleting the commit is not enough: replace the key |
| Pipeline access to AWS | OIDC: credentials that expire within the hour | A permanent AWS key stored in CI |
| Least privilege | The deploy role reaches two namespaces. The app role reads one file | `AdministratorAccess` "for now" |
| S3 | All public access blocked, encrypted by default | A public bucket "just for the demo" |
| Image scanning | Trivy blocks high and critical issues that have a fix. The app does not run as root | Scanning after the deployment, or ignoring results |
| Dependencies | Pinned versions, pip-audit, dependency review, Dependabot | Unpinned versions, never updated |
| Network | Only the load balancer is public. Pods and the database are private | A public database port |

**Be open about what is missing.** It earns more trust than a perfect list:

- The site uses HTTP. A real one needs a domain and an HTTPS certificate.
- The Kubernetes API accepts connections from any address, though only with valid AWS credentials.
  A real cluster would limit the addresses.
- The database has no permanent disk, so its data is lost if its pod restarts.

## 5. Wrap-up (12:30–13:30)

1. Show staging and production side by side: staging has the new color, production still has the old one.
   Approve change 2, and production changes by itself about a minute later. If it is not ready, show it on staging.
2. Three points to close on:
   - **Rollback:** every version is kept, and going back takes about a minute.
   - **Cost:** about $7 a day while it is on. One command deletes the paid part at night, and one rebuilds it.
   - **Lesson learned:** a required check is a stronger gate than a bot's approval.

## 6. Q&A (13:30–15:00)

- **Why Kubernetes for such a small app?** For the app alone, it is more than needed. The goal was to practice
  a real delivery process.
- **Why both S3 and PostgreSQL?** The prices never change, so a file is enough. Saved comparisons change while
  people use the app, so they need a database.
- **What happens if S3 is down?** Running pods keep working, because the prices are in memory. A new version
  would not start, so the old one stays live.
- **How do you know it is healthy?** Kubernetes checks every pod, a smoke test runs after each deployment, and
  CloudWatch shows requests, errors and response times, with an alarm. The next steps would be a message when
  the alarm fires, and logs that are kept after a pod is gone.
- **Is investing at once always better?** No. It won here because prices rose. In 2022, investing monthly lost less.
- **Is the data real?** Yes: daily prices of funds that track each market, with dividends included.

## Backup plan

| Problem | What to do |
|---|---|
| Checks or deployment are slow | Keep talking. Staging shows each change before production does |
| Change 2 is not live by 13:00 | Show it on staging, or its green pull request, and finish on time |
| The deployment fails | Good material: the old version is still live. Show that, then the failed step |
| Production is broken | Roll back with the command below |
| GitHub or AWS is down | Play the recording. The diagram also opens as a local file |
| No internet | Run the app on the laptop with the command below |

```bash
# Roll back, then approve production in GitHub Actions
gh workflow run rollback.yml -f environment=production -f image_tag=<commit that was live before>

# Run without internet (pull the image beforehand)
docker run --rm -p 8000:8000 -v "$PWD/data:/app/data:ro" galpah/devops_bar-ilan:<commit>
```

Record the backup during your rehearsal: merge, checks, approval and the changed page, cut to 90 seconds.

If you run long, cut the stack table to three rows: Kubernetes, GitHub Actions and Terraform.
