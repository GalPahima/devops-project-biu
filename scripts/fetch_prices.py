"""Download daily prices for 2020-2025 once, and write data/prices.csv.

Each market is represented by a fund that tracks it. Yahoo's adjusted close includes
dividends and splits, so the numbers are what an investor would really have earned.

Run it once, then upload the file: see "Price data" in README.md.
"""

import csv
import json
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.request import Request, urlopen

FUNDS = {
    "sp500": "SPY",
    "nasdaq100": "QQQ",
    "world": "URTH",
    "defense": "ITA",
    "financials": "XLF",
    "energy": "XLE",
}
START = datetime(2020, 1, 1, tzinfo=UTC)
END = datetime(2026, 1, 1, tzinfo=UTC)
OUTPUT = Path(__file__).parent.parent / "data" / "prices.csv"


def download(ticker: str) -> dict[date, float]:
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
        f"?period1={START.timestamp():.0f}&period2={END.timestamp():.0f}&interval=1d"
    )
    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=30) as response:
        chart = json.load(response)["chart"]["result"][0]
    closes = chart["indicators"]["adjclose"][0]["adjclose"]
    return {
        datetime.fromtimestamp(stamp, UTC).date(): close
        for stamp, close in zip(chart["timestamp"], closes, strict=True)
    }


def main() -> None:
    prices = {name: download(ticker) for name, ticker in FUNDS.items()}
    days = sorted(prices["sp500"])
    for name, series in prices.items():
        if sorted(series) != days or None in series.values():
            raise SystemExit(f"{name} is missing trading days")

    OUTPUT.parent.mkdir(exist_ok=True)
    with OUTPUT.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["date", *prices])
        for day in days:
            writer.writerow([day, *(f"{series[day]:.4f}" for series in prices.values())])
    print(f"{len(days)} trading days, {days[0]} to {days[-1]}, written to {OUTPUT}")


if __name__ == "__main__":
    main()
