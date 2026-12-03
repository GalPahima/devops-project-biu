from typing import Protocol

from app.models import Book, BookCreate


class Storage(Protocol):
    def list(self) -> list[Book]: ...
    def add(self, data: BookCreate) -> Book: ...
    def get(self, book_id: int) -> Book | None: ...
    def delete(self, book_id: int) -> bool: ...


class InMemoryStorage:
    def __init__(self) -> None:
        self._books: dict[int, Book] = {}
        self._next_id = 1

    def list(self) -> list[Book]:
        return list(self._books.values())

    def add(self, data: BookCreate) -> Book:
        book = Book(id=self._next_id, **data.model_dump())
        self._books[book.id] = book
        self._next_id += 1
        return book

    def get(self, book_id: int) -> Book | None:
        return self._books.get(book_id)

    def delete(self, book_id: int) -> bool:
        return self._books.pop(book_id, None) is not None
