"""Compare three simple ways to invest the same amount, on real prices from 2020 to 2025."""

from datetime import date
from typing import Self

from pydantic import BaseModel, Field, field_validator, model_validator

from app.prices import Prices

FIRST_YEAR = 2020
LAST_YEAR = 2025


class Asset(BaseModel):
    id: str
    name: str
    description: str
    fund: str


# To offer another market, add it here. Its id must be a column of the price file.
ASSETS = [
    Asset(
        id="sp500",
        name="S&P 500",
        description="500 of the largest U.S. companies",
        fund="SPY",
    ),
    Asset(
        id="nasdaq100",
        name="Nasdaq-100",
        description="100 large Nasdaq companies, mostly tech",
        fund="QQQ",
    ),
    Asset(
        id="world",
        name="World",
        description="About 1,300 companies in 23 developed countries",
        fund="URTH",
    ),
    Asset(
        id="defense",
        name="Defense",
        description="U.S. aircraft and defense makers",
        fund="ITA",
    ),
    Asset(
        id="financials",
        name="Financials",
        description="U.S. banks, insurers and payment companies",
        fund="XLF",
    ),
    Asset(
        id="energy",
        name="Energy",
        description="U.S. oil and gas companies",
        fund="XLE",
    ),
]
MIX = ["sp500", "nasdaq100", "world"]


class SimulationParams(BaseModel):
    asset: str = "sp500"
    from_year: int = Field(default=FIRST_YEAR, ge=FIRST_YEAR, le=LAST_YEAR)
    to_year: int = Field(default=LAST_YEAR, ge=FIRST_YEAR, le=LAST_YEAR)
    amount: float = Field(default=10_000, ge=100, le=1_000_000, description="U.S. dollars")

    @field_validator("asset")
    @classmethod
    def asset_is_offered(cls, value: str) -> str:
        offered = [asset.id for asset in ASSETS]
        if value not in offered:
            raise ValueError(f"asset must be one of: {', '.join(offered)}")
        return value

    @model_validator(mode="after")
    def years_in_order(self) -> Self:
        if self.from_year > self.to_year:
            raise ValueError("from_year must not be later than to_year")
        return self


class Outcome(BaseModel):
    id: str
    name: str
    values: list[float]
    final_value: float
    total_return: float
    largest_drop: float
    drop_from: date
    drop_to: date


class Simulation(BaseModel):
    params: SimulationParams
    months: int
    monthly_amount: float
    dates: list[date]
    outcomes: list[Outcome]


def invest_at_once(closes: list[float], amount: float) -> list[float]:
    return [amount * close / closes[0] for close in closes]


def month_starts(dates: list[date]) -> list[int]:
    """Return the position of the first trading day of each month."""
    return [i for i, day in enumerate(dates) if i == 0 or day.month != dates[i - 1].month]


def invest_monthly(closes: list[float], buy_days: list[int], amount: float) -> list[float]:
    """Buy with equal parts on each buy day. The rest waits as cash and earns nothing."""
    part = amount / len(buy_days)
    cash, units = amount, 0.0
    values = []
    for i, close in enumerate(closes):
        if i in buy_days:
            cash -= part
            units += part / close
        values.append(cash + units * close)
    return values


def measure(id: str, name: str, dates: list[date], values: list[float]) -> Outcome:
    peak = drop_from = drop_to = 0
    largest_drop = 0.0
    for i, value in enumerate(values):
        if value > values[peak]:
            peak = i
        drop = value / values[peak] - 1
        if drop < largest_drop:
            largest_drop, drop_from, drop_to = drop, peak, i
    return Outcome(
        id=id,
        name=name,
        values=[round(value, 2) for value in values],
        final_value=round(values[-1], 2),
        total_return=values[-1] / values[0] - 1,
        largest_drop=largest_drop,
        drop_from=dates[drop_from],
        drop_to=dates[drop_to],
    )


def simulate(prices: Prices, params: SimulationParams) -> Simulation:
    chosen = [
        i for i, day in enumerate(prices.dates) if params.from_year <= day.year <= params.to_year
    ]
    period = slice(chosen[0], chosen[-1] + 1)
    dates = prices.dates[period]
    closes = prices.closes[params.asset][period]
    buy_days = month_starts(dates)

    parts = [invest_at_once(prices.closes[id][period], params.amount / len(MIX)) for id in MIX]
    mix = [sum(day) for day in zip(*parts, strict=True)]

    return Simulation(
        params=params,
        months=len(buy_days),
        monthly_amount=round(params.amount / len(buy_days), 2),
        dates=dates,
        outcomes=[
            measure("once", "All at once", dates, invest_at_once(closes, params.amount)),
            measure(
                "monthly", "Every month", dates, invest_monthly(closes, buy_days, params.amount)
            ),
            measure("mix", "Simple mix", dates, mix),
        ],
    )
