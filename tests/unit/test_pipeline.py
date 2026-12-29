from urllib.error import URLError

import pytest
from fastapi.testclient import TestClient

from app import pipeline as pipeline_module
from app.main import app
from app.pipeline import Pipeline, job_state, pick_run, read_run


def run(
    name: str, status: str, actor: str = "GalPahima", title: str = "A change"
) -> dict[str, object]:
    return {
        "id": 1,
        "name": name,
        "status": status,
        "actor": {"login": actor},
        "display_title": title,
        "html_url": "https://github.com/run",
        "head_sha": "abc",
    }


def test_a_deployment_in_progress_comes_before_a_newer_pull_request() -> None:
    waiting = run("merge", "waiting")
    assert pick_run([run("pr", "in_progress"), waiting, run("merge", "completed")]) is waiting


def test_an_idle_pipeline_shows_the_latest_run_that_is_ours() -> None:
    latest = run("pr", "completed")
    others = [run("codeql", "in_progress"), run("pr", "in_progress", actor="dependabot[bot]")]
    assert pick_run([*others, latest, run("merge", "completed")]) is latest
    assert pick_run(others) is None


@pytest.mark.parametrize(
    ("status", "conclusion", "state"),
    [
        ("queued", None, "pending"),
        ("in_progress", None, "running"),
        ("waiting", None, "waiting"),
        ("completed", "success", "done"),
        ("completed", "skipped", "skipped"),
        ("completed", "timed_out", "failed"),
    ],
)
def test_job_states(status: str, conclusion: str | None, state: str) -> None:
    assert job_state({"status": status, "conclusion": conclusion}) == state


def test_live_reports_the_run_and_survives_a_github_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    online = True

    def fake_get_json(url: str, token: str | None = None) -> object:
        if "api.production" in url:
            return {"commit": "old"}
        if "api.staging" in url or not online:
            raise URLError("down")
        assert token == "secret"
        if "/jobs" in url:
            return {
                "jobs": [{"name": "rollback / deploy", "status": "waiting", "conclusion": None}]
            }
        return {"workflow_runs": [run("rollback", "waiting", title="Deploy to production: f00d")]}

    monkeypatch.setenv("GITHUB_TOKEN", "secret\n")
    monkeypatch.setattr(pipeline_module, "get_json", fake_get_json)
    monkeypatch.setattr(pipeline_module, "REFRESH_SECONDS", 0)
    monkeypatch.setattr(app.state, "pipeline", Pipeline(), raising=False)
    client = TestClient(app)

    body = client.get("/live").json()
    assert (body["run"]["environment"], body["run"]["commit"]) == ("production", "f00d")
    assert body["run"]["jobs"] == [{"name": "rollback / deploy", "state": "waiting"}]
    assert body["versions"] == {"staging": None, "production": "old"}
    assert body["problem"] is None

    online = False
    offline = client.get("/live").json()
    assert offline["run"] == body["run"]
    assert "GitHub" in offline["problem"]


def test_a_merge_shows_the_title_of_its_pull_request(monkeypatch: pytest.MonkeyPatch) -> None:
    merge = run("merge", "in_progress", title="Merge pull request #27 from GalPahima/demo")
    merge["head_commit"] = {"message": "Merge pull request #27 from GalPahima/demo\n\nAdd Energy"}
    monkeypatch.setattr(
        pipeline_module, "get_json", lambda url, token: {"workflow_runs": [merge], "jobs": []}
    )
    found = read_run(None)
    assert found is not None
    assert found.title == "Add Energy"
