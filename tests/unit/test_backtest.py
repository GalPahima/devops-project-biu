import pytest
from fastapi.testclient import TestClient

from app.backtest import BacktestParams, run_backtest, signals, simulate_prices
from app.main import app

client = TestClient(app)


def test_same_seed_gives_the_same_prices() -> None:
    assert simulate_prices("stressed", 7) == simulate_prices("stressed", 7)
    assert simulate_prices("stressed", 7) != simulate_prices("stressed", 8)


@pytest.mark.parametrize("strategy", ["crossover", "momentum", "reversion"])
def test_signals_do_not_look_ahead(strategy: str) -> None:
    prices = simulate_prices("trending", 7)
    params = BacktestParams(strategy=strategy, lookback=20, allow_short=True)
    assert signals(prices[:400], params) == signals(prices, params)[:400]


def test_a_signal_earns_the_next_days_return() -> None:
    params = BacktestParams(cost_bps=0)
    result = run_backtest(params)
    wanted = signals(simulate_prices(params.market, params.seed), params)
    entry = wanted.index(1)
    assert result.equity[entry] == 1
    assert result.equity[entry + 1] == pytest.approx(
        result.price[entry + 1] / result.price[entry], abs=1e-3
    )


def test_costs_lower_the_return() -> None:
    free = run_backtest(BacktestParams(cost_bps=0)).strategy_metrics
    costly = run_backtest(BacktestParams(cost_bps=50)).strategy_metrics
    assert costly.position_changes == free.position_changes > 0
    assert costly.total_return < free.total_return


def test_short_positions_only_when_allowed() -> None:
    assert -1 not in run_backtest(BacktestParams()).position
    assert -1 in run_backtest(BacktestParams(allow_short=True)).position


def test_backtest_route() -> None:
    r = client.get("/backtest", params={"strategy": "momentum", "market": "ranging", "seed": 3})
    assert r.status_code == 200
    assert r.json()["params"]["market"] == "ranging"
    assert client.get("/backtest", params={"lookback": 5}).status_code == 422
    assert client.get("/backtest", params={"strategy": "magic"}).status_code == 422


def test_page_and_the_assets_it_names_are_served() -> None:
    page = client.get("/")
    assert page.headers["content-type"].startswith("text/html")
    for asset in ("/static/app.js", "/static/style.css", "/static/fonts/archivo-latin.woff2"):
        assert asset in page.text
        assert client.get(asset).headers["cache-control"] == "no-cache"


def test_info_reports_the_deployed_commit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GIT_SHA", "abc1234")
    monkeypatch.setenv("APP_ENVIRONMENT", "staging")
    body = client.get("/info").json()
    assert (body["commit"], body["environment"]) == ("abc1234", "staging")
