import asyncio

import pytest
from botocore.exceptions import EndpointConnectionError, NoRegionError
from fastapi.testclient import TestClient

from app import metrics as metrics_module
from app.main import app
from app.metrics import Metrics, publish_forever


def by_name(data: list[dict[str, object]]) -> dict[object, dict[str, object]]:
    return {datum["MetricName"]: datum for datum in data}


def test_requests_errors_and_times_are_counted_once() -> None:
    metrics = Metrics()
    for seconds, status in [(0.010, 200), (0.010, 404), (0.250, 500)]:
        metrics.record(seconds, status)
    sent = by_name(metrics.take("staging"))
    assert (sent["Requests"]["Value"], sent["Errors"]["Value"]) == (3, 1)
    assert (sent["ResponseTime"]["Values"], sent["ResponseTime"]["Counts"]) == ([10, 250], [2, 1])
    assert sent["Requests"]["Dimensions"] == [{"Name": "Environment", "Value": "staging"}]

    idle = by_name(metrics.take("staging"))
    assert (idle["Requests"]["Value"], idle["Errors"]["Value"]) == (0, 0)
    assert "ResponseTime" not in idle


def test_a_datum_never_exceeds_the_cloudwatch_limit() -> None:
    metrics = Metrics()
    for milliseconds in range(200):
        metrics.record(milliseconds / 1000, 200)
    sizes = [len(d["Values"]) for d in metrics.take("staging") if d["MetricName"] == "ResponseTime"]
    assert sizes == [150, 50]


def test_pages_are_counted_but_health_checks_are_not(monkeypatch: pytest.MonkeyPatch) -> None:
    metrics = app.state.metrics
    metrics.take("staging")  # drop what other tests recorded
    monkeypatch.delattr(app.state, "prices", raising=False)
    client = TestClient(app, raise_server_exceptions=False)
    client.get("/healthz")
    client.get("/")
    assert client.get("/simulate").status_code == 500
    sent = by_name(metrics.take("staging"))
    assert (sent["Requests"]["Value"], sent["Errors"]["Value"]) == (2, 1)


def test_publishing_continues_after_a_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    class FakeCloudWatch:
        def put_metric_data(self, **request: object) -> None:
            calls.append(request["Namespace"])
            if len(calls) == 1:
                raise EndpointConnectionError(endpoint_url="cloudwatch")

    monkeypatch.setattr(metrics_module, "INTERVAL_SECONDS", 0.01)

    async def run_briefly() -> None:
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(
                publish_forever(FakeCloudWatch(), Metrics(), "PaperEdge", "staging"), 0.5
            )

    asyncio.run(run_briefly())
    assert len(calls) > 1
    assert set(calls) == {"PaperEdge"}


def test_app_does_not_start_when_metrics_are_misconfigured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PRICES_URI", "tests/fixtures/prices.csv")
    monkeypatch.setenv("METRICS_NAMESPACE", "PaperEdge")
    monkeypatch.setenv("AWS_CONFIG_FILE", "missing")
    monkeypatch.setenv("AWS_REGION", "us-east-1")  # boto3 reads AWS_DEFAULT_REGION, not this
    monkeypatch.delenv("AWS_DEFAULT_REGION", raising=False)
    with pytest.raises(NoRegionError), TestClient(app):
        pass
