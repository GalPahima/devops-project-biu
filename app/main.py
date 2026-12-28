import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, cast

import asyncpg
from fastapi import Depends, FastAPI, HTTPException, Request, Response, status

from app.models import Book, BookCreate
from app.storage import InMemoryStorage, PostgresStorage, Storage


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    url = os.getenv("DATABASE_URL")
    if not url:
        yield
        return
    async with asyncpg.create_pool(url) as pool:
        storage = PostgresStorage(pool)
        await storage.init_schema()
        application.state.storage = storage
        yield


app = FastAPI(title="Reading List API", version="0.3.0", lifespan=lifespan)
app.state.storage = InMemoryStorage()


def get_storage(request: Request) -> Storage:
    return cast(Storage, request.app.state.storage)


StorageDep = Annotated[Storage, Depends(get_storage)]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/books", response_model=list[Book])
async def list_books(storage: StorageDep) -> list[Book]:
    return await storage.list()


@app.post("/books", response_model=Book, status_code=status.HTTP_201_CREATED)
async def add_book(data: BookCreate, storage: StorageDep) -> Book:
    return await storage.add(data)


@app.get("/books/{book_id}", response_model=Book)
async def get_book(book_id: int, storage: StorageDep) -> Book:
    book = await storage.get(book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    return book


@app.delete("/books/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_book(book_id: int, storage: StorageDep) -> Response:
    if not await storage.delete(book_id):
        raise HTTPException(status_code=404, detail="Book not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
