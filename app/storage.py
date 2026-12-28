from typing import Protocol

import asyncpg

from app.models import Book, BookCreate


class Storage(Protocol):
    async def list(self) -> list[Book]: ...
    async def add(self, data: BookCreate) -> Book: ...
    async def get(self, book_id: int) -> Book | None: ...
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

    async def delete(self, book_id: int) -> bool:
        return self._books.pop(book_id, None) is not None


SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    read BOOLEAN NOT NULL DEFAULT FALSE
)
"""


class PostgresStorage:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def init_schema(self) -> None:
        await self._pool.execute(SCHEMA)

    async def list(self) -> list[Book]:
        rows = await self._pool.fetch("SELECT id, title, author, read FROM books ORDER BY id")
        return [Book(**dict(row)) for row in rows]

    async def add(self, data: BookCreate) -> Book:
        row = await self._pool.fetchrow(
            "INSERT INTO books (title, author, read) VALUES ($1, $2, $3) "
            "RETURNING id, title, author, read",
            data.title,
            data.author,
            data.read,
        )
        return Book(**dict(row))

    async def get(self, book_id: int) -> Book | None:
        row = await self._pool.fetchrow(
            "SELECT id, title, author, read FROM books WHERE id = $1", book_id
        )
        return Book(**dict(row)) if row else None

    async def delete(self, book_id: int) -> bool:
        result = await self._pool.execute("DELETE FROM books WHERE id = $1", book_id)
        return str(result) == "DELETE 1"
