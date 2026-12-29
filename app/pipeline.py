"""Report what the delivery pipeline is doing now, for the live diagram."""

import asyncio
import json
import os
import re
import time
from typing import Any, Literal
from urllib.request import Request, urlopen

from pydantic import BaseModel

REPOSITORY = "GalPahima/devops-project-biu"
ENVIRONMENTS = ["staging", "production"]
# Two calls to GitHub for each refresh: 5,000 calls an hour with a token, 60 without.
REFRESH_SECONDS = 5
REFRESH_SECONDS_WITHOUT_TOKEN = 150

State = Literal["pending", "running", "waiting", "done", "failed", "skipped"]
Kind = Literal["pr", "merge", "rollback"]


class Job(BaseModel):
    name: str
    state: State


class Run(BaseModel):
    kind: Kind
    title: str
    url: str
    commit: str
    environment: str | None
    active: bool
    jobs: list[Job]


class Live(BaseModel):
    run: Run | None = None
    versions: dict[str, str | None] = {}  # the commit running in each environment
    problem: str | None = None
    refresh_seconds: int


def get_json(url: str, token: str | None = None) -> Any:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    with urlopen(Request(url, headers=headers), timeout=4) as response:
        return json.load(response)


def job_state(job: dict[str, Any]) -> State:
    if job["status"] == "completed":
        endings: dict[str, State] = {
            "success": "done",
            "skipped": "skipped",
            "cancelled": "skipped",
        }
        return endings.get(job["conclusion"], "failed")
    states: dict[str, State] = {"in_progress": "running", "waiting": "waiting"}
    return states.get(job["status"], "pending")


def pick_run(runs: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Prefer a deployment in progress, then a pull request in progress, then the latest run."""
    ours = [
        run
        for run in runs
        if run["name"] in ("pr", "merge", "rollback") and run["actor"]["login"] != "dependabot[bot]"
    ]
    active = [run for run in ours if run["status"] != "completed"]
    deploying = [run for run in active if run["name"] != "pr"]
    return next(iter(deploying or active or ours), None)


def read_run(token: str | None) -> Run | None:
    api = f"https://api.github.com/repos/{REPOSITORY}/actions/runs"
    run = pick_run(get_json(f"{api}?per_page=30", token)["workflow_runs"])
    if run is None:
        return None
    jobs = get_json(f"{api}/{run['id']}/jobs?per_page=50", token)["jobs"]
    title = str(run["display_title"])
    # rollback.yml puts the environment and the image in the title of its runs.
    target = re.match(r"Deploy to (\w+): (\w+)", title)
    if title.startswith("Merge pull request"):
        # GitHub puts the pull request's own title in the last line of the merge commit.
        title = str(run["head_commit"]["message"]).splitlines()[-1]
    return Run(
        kind=run["name"],
        title=title,
        url=run["html_url"],
        commit=target[2] if target else run["head_sha"],
        environment=target[1] if target else None,
        active=run["status"] != "completed",
        jobs=[Job(name=job["name"], state=job_state(job)) for job in jobs],
    )


def read_version(environment: str) -> str | None:
    try:
        return str(get_json(f"http://api.{environment}.svc.cluster.local/info")["commit"])
    except (OSError, ValueError, KeyError):
        return None


class Pipeline:
    """Share one answer between all viewers. Nothing is fetched while nobody is watching."""

    def __init__(self) -> None:
        self._token = (os.getenv("GITHUB_TOKEN") or "").strip() or None
        self._lock = asyncio.Lock()
        self._read_at = float("-inf")
        self._run: Run | None = None
        self._problem: str | None = None

    async def read(self) -> Live:
        refresh = REFRESH_SECONDS if self._token else REFRESH_SECONDS_WITHOUT_TOKEN
        async with self._lock:
            if time.monotonic() - self._read_at >= refresh - 1:
                self._read_at = time.monotonic()
                try:
                    self._run = await asyncio.to_thread(read_run, self._token)
                    self._problem = None
                except (OSError, ValueError, KeyError):
                    self._problem = "GitHub did not answer. Showing the last known state."
        versions = await asyncio.gather(*(asyncio.to_thread(read_version, e) for e in ENVIRONMENTS))
        return Live(
            run=self._run,
            versions=dict(zip(ENVIRONMENTS, versions, strict=True)),
            problem=self._problem,
            refresh_seconds=REFRESH_SECONDS,
        )
