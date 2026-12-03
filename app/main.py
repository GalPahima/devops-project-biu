from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Response, status

from app.models import Book, BookCreate
from app.storage import InMemoryStorage, Storage

app = FastAPI(title="Reading List API", version="0.1.0")
_storage = InMemoryStorage()


def get_storage() -> Storage:
    return _storage


StorageDep = Annotated[Storage, Depends(get_storage)]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/books", response_model=list[Book])
def list_books(storage: StorageDep) -> list[Book]:
    return storage.list()


@app.post("/books", response_model=Book, status_code=status.HTTP_201_CREATED)
def add_book(data: BookCreate, storage: StorageDep) -> Book:
    return storage.add(data)


@app.get("/books/{book_id}", response_model=Book)
def get_book(book_id: int, storage: StorageDep) -> Book:
    book = storage.get(book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    return book


@app.delete("/books/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_book(book_id: int, storage: StorageDep) -> Response:
    if not storage.delete(book_id):
        raise HTTPException(status_code=404, detail="Book not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
