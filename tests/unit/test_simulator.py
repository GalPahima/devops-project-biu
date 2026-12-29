from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import prices as prices_module
from app.main import app
from app.prices import Prices, load_prices
from app.simulator import ASSETS, MIX, SimulationParams, simulate

FIXTURE = Path(__file__).parent.parent / "fixtures" / "prices.csv"

DATES = [date(2020, 1, 2), date(2020, 1, 31), date(2020, 2, 3), date(2020, 2, 28), date(2021, 1, 4)]
PRICES = Prices(
    source="test",
    dates=DATES,
    closes={
        "sp500": [100, 120, 60, 90, 180],
        "nasdaq100": [10, 10, 10, 20, 20],
        "world": [50, 50, 50, 50, 50],
    },
)


def test_all_at_once_follows_the_price() -> None:
    once = simulate(PRICES, SimulationParams(amount=1000)).outcomes[0]
    assert once.values == [1000, 1200, 600, 900, 1800]
    assert once.final_value == 1800
    assert once.total_return == pytest.approx(0.8)


def test_largest_drop_runs_from_the_peak_to_the_bottom() -> None:
    once = simulate(PRICES, SimulationParams()).outcomes[0]
    assert once.largest_drop == pytest.approx(-0.5)
    assert (once.drop_from, once.drop_to) == (date(2020, 1, 31), date(2020, 2, 3))


def test_monthly_buys_on_the_first_trading_day_and_keeps_the_rest_in_cash() -> None:
    result = simulate(PRICES, SimulationParams(amount=1000, to_year=2020))
    assert (result.months, result.monthly_amount) == (2, 500)
    # 5 units at 100, then 8.33 units at 60.
    assert result.outcomes[1].values == [1000, 1100, 800, 1200]


def test_mix_splits_the_money_equally() -> None:
    mix = simulate(PRICES, SimulationParams(amount=900)).outcomes[2]
    assert mix.values == [900, 960, 780, 1170, 1440]


def test_the_period_starts_from_its_own_first_price() -> None:
    result = simulate(PRICES, SimulationParams(amount=1000, from_year=2021))
    assert result.dates == [date(2021, 1, 4)]
    assert [outcome.final_value for outcome in result.outcomes] == [1000, 1000, 1000]


def test_prices_are_read_from_s3(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeS3:
        def get_object(self, **where: str) -> dict[str, object]:
            assert where == {"Bucket": "some-bucket", "Key": "folder/prices.csv"}
            return {"Body": FIXTURE.open("rb")}

    monkeypatch.setattr(prices_module.boto3, "client", lambda service: FakeS3())
    loaded = load_prices("s3://some-bucket/folder/prices.csv")
    assert loaded.source == "Amazon S3"
    assert loaded.closes == load_prices(str(FIXTURE)).closes


def test_app_does_not_start_without_prices(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PRICES_URI", "missing.csv")
    with pytest.raises(FileNotFoundError), TestClient(app):
        pass


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(app.state, "prices", load_prices(str(FIXTURE)), raising=False)
    return TestClient(app)


def test_every_offered_asset_can_be_simulated(client: TestClient) -> None:
    assets = client.get("/assets").json()
    assert {*MIX} <= {asset["id"] for asset in assets}
    assert len(assets) == len(ASSETS)
    for asset in assets:
        result = client.get("/simulate", params={"asset": asset["id"], "from_year": 2022})
        assert result.status_code == 200
        body = result.json()
        assert body["months"] == 48
        assert all(len(o["values"]) == len(body["dates"]) for o in body["outcomes"])


@pytest.mark.parametrize(
    "params",
    [
        {"asset": "bitcoin"},
        {"from_year": 2019},
        {"to_year": 2026},
        {"from_year": 2024, "to_year": 2022},
        {"amount": 0},
        {"amount": "nan"},
    ],
)
def test_invalid_simulation_returns_422(client: TestClient, params: dict[str, str | int]) -> None:
    assert client.get("/simulate", params=params).status_code == 422


def test_pages_and_the_assets_they_name_are_served(client: TestClient) -> None:
    page = client.get("/")
    assert page.headers["content-type"].startswith("text/html")
    for asset in (
        "/static/app.js",
        "/static/style.css",
        "/static/fonts/archivo-latin.woff2",
        "/static/architecture.html",
    ):
        assert asset in page.text
        assert client.get(asset).headers["cache-control"] == "no-cache"


def test_api_page_links_back_to_the_app(client: TestClient) -> None:
    assert '<a href="/"' in client.get("/docs").text


def test_info_reports_the_deployed_commit(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GIT_SHA", "abc1234")
    monkeypatch.setenv("APP_ENVIRONMENT", "staging")
    body = client.get("/info").json()
    assert (body["commit"], body["environment"]) == ("abc1234", "staging")
    assert (body["prices_from"], body["prices_until"]) == ("local file", "2025-12-25")
