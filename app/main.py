import os
import socket
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any, cast

import asyncpg
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.models import Book, BookCreate, ReleaseInfo
from app.prices import LOCAL_FILE, Prices, load_prices
from app.simulator import ASSETS, Asset, Simulation, SimulationParams, simulate
from app.storage import InMemoryStorage, PostgresStorage, Storage

STATIC = Path(__file__).parent / "static"
REVALIDATE = {"Cache-Control": "no-cache"}
MAX_BOOK_ID = 2**31 - 1  # PostgreSQL SERIAL


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    # Loaded once. If the file cannot be read, the app does not start, so Kubernetes
    # keeps the previous version running.
    application.state.prices = load_prices(os.getenv("PRICES_URI") or LOCAL_FILE)
    url = os.getenv("DATABASE_URL")
    if not url:
        yield
        return
    async with asyncpg.create_pool(url) as pool:
        storage = PostgresStorage(pool)
        await storage.init_schema()
        application.state.storage = storage
        yield


app = FastAPI(
    title="Paper Edge",
    description="Compare simple ways to invest, on real prices from 2020 to 2025.",
    version="2.1.0",
    lifespan=lifespan,
)
app.state.storage = InMemoryStorage()


class RevalidatedStaticFiles(StaticFiles):
    """Make browsers check for a new version, so a deployment shows on the next load."""

    def file_response(self, *args: Any, **kwargs: Any) -> Response:
        response = super().file_response(*args, **kwargs)
        response.headers.update(REVALIDATE)
        return response


app.mount("/static", RevalidatedStaticFiles(directory=STATIC), name="static")


def get_storage(request: Request) -> Storage:
    return cast(Storage, request.app.state.storage)


def get_prices(request: Request) -> Prices:
    return cast(Prices, request.app.state.prices)


def not_found(book_id: int) -> HTTPException:
    return HTTPException(status_code=404, detail=f"no book with id {book_id}")


def existing_id_range(book_id: int) -> int:
    if not 0 < book_id <= MAX_BOOK_ID:
        raise not_found(book_id)
    return book_id


StorageDep = Annotated[Storage, Depends(get_storage)]
PricesDep = Annotated[Prices, Depends(get_prices)]
BookId = Annotated[int, Depends(existing_id_range)]


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(STATIC / "index.html", headers=REVALIDATE)


@app.get("/health", include_in_schema=False)
@app.get("/healthz", tags=["operations"])
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/info", tags=["operations"])
async def info(prices: PricesDep) -> ReleaseInfo:
    """Say which build answered, where it runs, and where its prices came from."""
    return ReleaseInfo(
        version=app.version,
        commit=os.getenv("GIT_SHA") or "dev",
        environment=os.getenv("APP_ENVIRONMENT") or "local",
        pod=socket.gethostname(),
        prices_from=prices.source,
        prices_until=prices.dates[-1],
    )


@app.get("/books", tags=["books"])
async def list_books(storage: StorageDep) -> list[Book]:
    return await storage.list()


@app.post("/books", status_code=status.HTTP_201_CREATED, tags=["books"])
async def add_book(data: BookCreate, storage: StorageDep, response: Response) -> Book:
    book = await storage.add(data)
    response.headers["Location"] = f"/books/{book.id}"
    return book


@app.get("/books/{book_id}", tags=["books"])
async def get_book(book_id: BookId, storage: StorageDep) -> Book:
    book = await storage.get(book_id)
    if book is None:
        raise not_found(book_id)
    return book


@app.put("/books/{book_id}", tags=["books"])
async def replace_book(book_id: BookId, data: BookCreate, storage: StorageDep) -> Book:
    book = await storage.update(book_id, data)
    if book is None:
        raise not_found(book_id)
    return book


@app.delete("/books/{book_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["books"])
async def delete_book(book_id: BookId, storage: StorageDep) -> Response:
    if not await storage.delete(book_id):
        raise not_found(book_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get("/assets", tags=["simulator"])
async def list_assets() -> list[Asset]:
    return ASSETS


# A plain def: FastAPI runs it in a worker thread, so the calculation never blocks the event loop.
@app.get("/simulate", tags=["simulator"])
def run_simulation(params: Annotated[SimulationParams, Query()], prices: PricesDep) -> Simulation:
    """Invest the same amount in three ways, and compare the results."""
    return simulate(prices, params)
