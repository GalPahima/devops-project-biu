"""Send request counts, errors and response times to Amazon CloudWatch."""

import asyncio
import logging
from collections import Counter
from itertools import batched
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

INTERVAL_SECONDS = 30
MAX_VALUES = 150  # CloudWatch's limit for one datum

log = logging.getLogger("uvicorn.error")


class Metrics:
    def __init__(self) -> None:
        self._times: Counter[int] = Counter()
        self._errors = 0

    def record(self, seconds: float, status: int) -> None:
        self._times[round(seconds * 1000)] += 1
        self._errors += status >= 500

    def take(self, environment: str) -> list[dict[str, Any]]:
        """Return what was recorded since the last call. Zeros are sent too: silence means down."""
        times, errors = self._times, self._errors
        self._times, self._errors = Counter(), 0
        data: list[dict[str, Any]] = [
            {"MetricName": "Requests", "Value": times.total(), "Unit": "Count"},
            {"MetricName": "Errors", "Value": errors, "Unit": "Count"},
        ]
        for part in batched(times.items(), MAX_VALUES):
            values, counts = zip(*part, strict=True)
            data.append(
                {
                    "MetricName": "ResponseTime",
                    "Values": list(values),
                    "Counts": list(counts),
                    "Unit": "Milliseconds",
                }
            )
        for datum in data:
            datum["Dimensions"] = [{"Name": "Environment", "Value": environment}]
        return data


async def publish_forever(metrics: Metrics, namespace: str, environment: str) -> None:
    client = boto3.client("cloudwatch")
    while True:
        await asyncio.sleep(INTERVAL_SECONDS)
        data = metrics.take(environment)
        try:
            await asyncio.to_thread(client.put_metric_data, Namespace=namespace, MetricData=data)
        except (BotoCoreError, ClientError) as error:
            log.warning("Metrics were not sent: %s", error)
