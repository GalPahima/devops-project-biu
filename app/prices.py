"""Load the daily price table once, from Amazon S3 or from a local file."""

import csv
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

import boto3

LOCAL_FILE = "data/prices.csv"


@dataclass(frozen=True)
class Prices:
    source: str
    dates: list[date]
    closes: dict[str, list[float]]


def read_text(uri: str) -> str:
    url = urlparse(uri)
    if url.scheme == "s3":
        found = boto3.client("s3").get_object(Bucket=url.netloc, Key=url.path.lstrip("/"))
        return str(found["Body"].read().decode())
    return Path(uri).read_text(encoding="utf-8")


def load_prices(uri: str) -> Prices:
    rows = list(csv.DictReader(read_text(uri).splitlines()))
    return Prices(
        source="Amazon S3" if uri.startswith("s3://") else "local file",
        dates=[date.fromisoformat(row["date"]) for row in rows],
        closes={
            name: [float(row[name]) for row in rows]
            for name in (rows[0] if rows else {})
            if name != "date"
        },
    )
