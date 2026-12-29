from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Protocol

import asyncpg

from app.models import Book, BookCreate, Comparison
from app.simulator import SimulationParams

LISTED_COMPARISONS = 12


class Storage(Protocol):
    async def list(self) -> list[Book]: ...
    async def add(self, data: BookCreate) -> Book: ...
    async def get(self, book_id: int) -> Book | None: ...
    async def update(self, book_id: int, data: BookCreate) -> Book | None: ...
    async def delete(self, book_id: int) -> bool: ...
    async def list_comparisons(self) -> Sequence[Comparison]: ...
    async def save_comparison(self, data: SimulationParams) -> Comparison: ...
    async def delete_comparison(self, comparison_id: int) -> bool: ...


class InMemoryStorage:
    def __init__(self) -> None:
        self._books: dict[int, Book] = {}
        self._next_id = 1
        self._comparisons: list[Comparison] = []
        self._next_comparison_id = 1

    async def list(self) -> list[Book]:
        return list(self._books.values())

    async def add(self, data: BookCreate) -> Book:
        book = Book(id=self._next_id, **data.model_dump())
        self._books[book.id] = book
        self._next_id += 1
        return book

    async def get(self, book_id: int) -> Book | None:
        return self._books.get(book_id)

    async def update(self, book_id: int, data: BookCreate) -> Book | None:
        if book_id not in self._books:
            return None
        self._books[book_id] = Book(id=book_id, **data.model_dump())
        return self._books[book_id]

    async def delete(self, book_id: int) -> bool:
        return self._books.pop(book_id, None) is not None

    async def list_comparisons(self) -> Sequence[Comparison]:
        return self._comparisons[::-1][:LISTED_COMPARISONS]

    async def save_comparison(self, data: SimulationParams) -> Comparison:
        choices = data.model_dump()
        same = next(
            (c for c in self._comparisons if choices.items() <= c.model_dump().items()), None
        )
        if same:
            self._comparisons.remove(same)
        saved = Comparison(
            id=same.id if same else self._next_comparison_id, saved_at=datetime.now(UTC), **choices
        )
        self._next_comparison_id += same is None
        self._comparisons.append(saved)
        return saved

    async def delete_comparison(self, comparison_id: int) -> bool:
        kept = [c for c in self._comparisons if c.id != comparison_id]
        found = len(kept) < len(self._comparisons)
        self._comparisons = kept
        return found


# The ALTER upgrades tables created before version 1.0.0. The column is nullable,
# so an older image still works against the same table after a rollback.
SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    year INTEGER,
    read BOOLEAN NOT NULL DEFAULT FALSE
);
ALTER TABLE books ADD COLUMN IF NOT EXISTS year INTEGER;
CREATE TABLE IF NOT EXISTS comparisons (
    id SERIAL PRIMARY KEY,
    asset TEXT NOT NULL,
    from_year INTEGER NOT NULL,
    to_year INTEGER NOT NULL,
    amount DOUBLE PRECISION NOT NULL,
    saved_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (asset, from_year, to_year, amount)
);
"""


class PostgresStorage:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def init_schema(self) -> None:
        await self._pool.execute(SCHEMA)

    async def list(self) -> list[Book]:
        rows = await self._pool.fetch("SELECT id, title, author, year, read FROM books ORDER BY id")
        return [Book(**dict(row)) for row in rows]

    async def add(self, data: BookCreate) -> Book:
        row = await self._pool.fetchrow(
            "INSERT INTO books (title, author, year, read) VALUES ($1, $2, $3, $4) "
            "RETURNING id, title, author, year, read",
            data.title,
            data.author,
            data.year,
            data.read,
        )
        return Book(**dict(row))

    async def get(self, book_id: int) -> Book | None:
        row = await self._pool.fetchrow(
            "SELECT id, title, author, year, read FROM books WHERE id = $1", book_id
        )
        return Book(**dict(row)) if row else None

    async def update(self, book_id: int, data: BookCreate) -> Book | None:
        row = await self._pool.fetchrow(
            "UPDATE books SET title = $2, author = $3, year = $4, read = $5 WHERE id = $1 "
            "RETURNING id, title, author, year, read",
            book_id,
            data.title,
            data.author,
            data.year,
            data.read,
        )
        return Book(**dict(row)) if row else None

    async def delete(self, book_id: int) -> bool:
        result = await self._pool.execute("DELETE FROM books WHERE id = $1", book_id)
        return str(result) == "DELETE 1"

    async def list_comparisons(self) -> Sequence[Comparison]:
        rows = await self._pool.fetch(
            "SELECT * FROM comparisons ORDER BY saved_at DESC LIMIT $1", LISTED_COMPARISONS
        )
        return [Comparison(**dict(row)) for row in rows]

    async def save_comparison(self, data: SimulationParams) -> Comparison:
        row = await self._pool.fetchrow(
            "INSERT INTO comparisons (asset, from_year, to_year, amount) VALUES ($1, $2, $3, $4) "
            "ON CONFLICT (asset, from_year, to_year, amount) DO UPDATE SET saved_at = now() "
            "RETURNING *",
            data.asset,
            data.from_year,
            data.to_year,
            data.amount,
        )
        return Comparison(**dict(row))

    async def delete_comparison(self, comparison_id: int) -> bool:
        result = await self._pool.execute("DELETE FROM comparisons WHERE id = $1", comparison_id)
        return str(result) == "DELETE 1"
