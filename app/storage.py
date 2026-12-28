from typing import Protocol

import asyncpg

from app.models import Book, BookCreate


class Storage(Protocol):
    async def list(self) -> list[Book]: ...
    async def add(self, data: BookCreate) -> Book: ...
    async def get(self, book_id: int) -> Book | None: ...
    async def update(self, book_id: int, data: BookCreate) -> Book | None: ...
    async def delete(self, book_id: int) -> bool: ...


class InMemoryStorage:
    def __init__(self) -> None:
        self._books: dict[int, Book] = {}
        self._next_id = 1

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
