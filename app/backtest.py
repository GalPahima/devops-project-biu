"""Backtests of three textbook trading rules on simulated daily prices."""

import math
from random import Random
from statistics import fmean, pstdev
from typing import Literal

from pydantic import BaseModel, Field

TRADING_DAYS = 252
DAYS = 3 * TRADING_DAYS

StrategyId = Literal["crossover", "momentum", "reversion"]
MarketId = Literal["trending", "ranging", "stressed"]


class SourceBook(BaseModel):
    title: str
    author: str
    year: int


class Strategy(BaseModel):
    id: StrategyId
    name: str
    rule: str
    default_lookback: int
    book: SourceBook


class BacktestParams(BaseModel):
    strategy: StrategyId = "crossover"
    market: MarketId = "trending"
    seed: int = Field(default=7, ge=0, le=999_999, description="Same seed, same prices")
    lookback: int = Field(default=60, ge=10, le=200, description="Trading days")
    cost_bps: float = Field(default=5, ge=0, le=50, description="Cost per unit traded")
    allow_short: bool = False


class Metrics(BaseModel):
    total_return: float
    annual_return: float
    volatility: float
    sharpe: float
    max_drawdown: float
    position_changes: int
    time_in_market: float


class BacktestResult(BaseModel):
    params: BacktestParams
    price: list[float]
    equity: list[float]
    benchmark: list[float]
    position: list[int]
    strategy_metrics: Metrics
    benchmark_metrics: Metrics


STRATEGIES = [
    Strategy(
        id="crossover",
        name="Average crossover",
        rule="Hold while the fast average is above the slow one. "
        "The fast window is a quarter of the lookback.",
        default_lookback=60,
        book=SourceBook(title="Following the Trend", author="Andreas F. Clenow", year=2012),
    ),
    Strategy(
        id="momentum",
        name="Momentum",
        rule="Hold while the price is higher than it was one lookback ago.",
        default_lookback=90,
        book=SourceBook(
            title="Quantitative Momentum", author="Wesley R. Gray and Jack R. Vogel", year=2016
        ),
    ),
    Strategy(
        id="reversion",
        name="Mean reversion",
        rule="Buy one standard deviation below the average, and sell when the price returns to it.",
        default_lookback=20,
        book=SourceBook(
            title="Algorithmic Trading: Winning Strategies and Their Rationale",
            author="Ernest P. Chan",
            year=2013,
        ),
    ),
]


def simulate_prices(market: MarketId, seed: int, days: int = DAYS) -> list[float]:
    """Return days + 1 closing prices, starting at 100."""
    # Seeded on purpose: these are simulated prices, not secrets.
    rng = Random(f"{market}:{seed}")  # nosec B311
    daily = math.sqrt(TRADING_DAYS)
    log_price = 0.0
    prices = [100.0]

    rising = rng.random() < 0.6
    regime_left = 0
    log_vol = 0.0

    for _ in range(days):
        if market == "trending":
            if regime_left == 0:
                rising = not rising
                regime_left = rng.randint(70, 190)
            regime_left -= 1
            drift = 0.50 if rising else -0.30
            log_price += drift / TRADING_DAYS + rng.gauss(0, 0.15 / daily)
        elif market == "ranging":
            log_price += -0.06 * log_price + rng.gauss(0, 0.22 / daily)
        else:
            log_vol = 0.97 * log_vol + rng.gauss(0, 0.12)
            log_price += 0.10 / TRADING_DAYS + rng.gauss(0, 0.20 * math.exp(log_vol) / daily)
            if rng.random() < 0.01:
                log_price += rng.gauss(-0.05, 0.03)
        prices.append(100 * math.exp(log_price))
    return prices


def signals(prices: list[float], params: BacktestParams) -> list[int]:
    """Return the position wanted at each close: 1 long, 0 flat, -1 short."""
    lookback = params.lookback
    wanted = [0] * len(prices)
    state = 0
    for t in range(lookback, len(prices)):
        window = prices[t - lookback + 1 : t + 1]
        if params.strategy == "crossover":
            state = 1 if fmean(window[-max(2, lookback // 4) :]) > fmean(window) else -1
        elif params.strategy == "momentum":
            state = 1 if prices[t] > prices[t - lookback] else -1
        else:
            mean = fmean(window)
            spread = math.sqrt(fmean([(p - mean) ** 2 for p in window]))
            z = (prices[t] - mean) / spread
            if z < -1:
                state = 1
            elif z > 1:
                state = -1
            elif z * state >= 0:
                state = 0
        wanted[t] = state if params.allow_short else max(0, state)
    return wanted


def measure(curve: list[float], position: list[int]) -> Metrics:
    returns = [b / a - 1 for a, b in zip(curve, curve[1:], strict=False)]
    deviation = pstdev(returns)
    peak = curve[0]
    drawdown = 0.0
    for value in curve:
        peak = max(peak, value)
        drawdown = min(drawdown, value / peak - 1)
    return Metrics(
        total_return=curve[-1] / curve[0] - 1,
        annual_return=(curve[-1] / curve[0]) ** (TRADING_DAYS / len(returns)) - 1,
        volatility=deviation * math.sqrt(TRADING_DAYS),
        sharpe=fmean(returns) / deviation * math.sqrt(TRADING_DAYS) if deviation else 0.0,
        max_drawdown=drawdown,
        position_changes=sum(a != b for a, b in zip(position, position[1:], strict=False)),
        time_in_market=sum(p != 0 for p in position[1:]) / len(returns),
    )


def run_backtest(params: BacktestParams) -> BacktestResult:
    prices = simulate_prices(params.market, params.seed)
    # A signal seen at one close earns the next day's return, never the same day's.
    position = [0, *signals(prices, params)[:-1]]
    cost = params.cost_bps / 10_000

    equity = [1.0]
    for t in range(1, len(prices)):
        gross = position[t] * (prices[t] / prices[t - 1] - 1)
        traded = abs(position[t] - position[t - 1])
        equity.append(equity[-1] * (1 + gross - traded * cost))
    benchmark = [p / prices[0] for p in prices]

    return BacktestResult(
        params=params,
        price=[round(p, 2) for p in prices],
        equity=[round(v, 5) for v in equity],
        benchmark=[round(v, 5) for v in benchmark],
        position=position,
        strategy_metrics=measure(equity, position),
        benchmark_metrics=measure(benchmark, [1] * len(prices)),
    )
