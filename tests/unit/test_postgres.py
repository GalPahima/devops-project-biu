import asyncio
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import BookCreate
from app.simulator import SimulationParams
from app.storage import InMemoryStorage, PostgresStorage

ROW = {"id": 1, "title": "Dune", "author": "Frank Herbert", "year": 1965, "read": False}


class FakePool:
    async def __aenter__(self) -> "FakePool":
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def execute(self, query: str, *args: Any) -> str:
        return "DELETE 1" if args == (1,) else "DELETE 0"

    async def fetch(self, query: str) -> list[dict[str, Any]]:
        return [ROW]

    async def fetchrow(self, query: str, *args: Any) -> dict[str, Any] | None:
        return None if args[0] == 99 else ROW


def test_postgres_storage() -> None:
    async def scenario() -> None:
        storage = PostgresStorage(FakePool())
        await storage.init_schema()
        assert [b.id for b in await storage.list()] == [1]
        assert (await storage.add(BookCreate(title="Dune", author="Frank Herbert"))).id == 1
        assert await storage.get(1) is not None
        assert await storage.get(99) is None
        book = BookCreate(title="Dune", author="Frank Herbert")
        assert await storage.update(1, book) is not None
        assert await storage.update(99, book) is None
        assert await storage.delete(1) is True
        assert await storage.delete(99) is False

    asyncio.run(scenario())


def test_postgres_comparisons() -> None:
    row = {**SimulationParams().model_dump(), "id": 1, "saved_at": datetime.now(UTC)}

    class ComparisonPool(FakePool):
        async def fetch(self, query: str, *args: Any) -> list[dict[str, Any]]:
            return [{**row, "asset": "added-later"}]

        async def fetchrow(self, query: str, *args: Any) -> dict[str, Any]:
            return row

    async def scenario() -> None:
        storage = PostgresStorage(ComparisonPool())
        assert (await storage.save_comparison(SimulationParams())).id == 1
        assert [c.asset for c in await storage.list_comparisons()] == ["added-later"]
        assert await storage.delete_comparison(1) is True
        assert await storage.delete_comparison(2) is False

    asyncio.run(scenario())


def test_database_url_selects_postgres(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://fake")
    monkeypatch.setenv("PRICES_URI", "tests/fixtures/prices.csv")
    monkeypatch.setattr("asyncpg.create_pool", lambda url: FakePool())
    with TestClient(app) as client:
        assert client.get("/books").json() == [ROW]
    app.state.storage = InMemoryStorage()
