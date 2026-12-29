import json
import asyncio
import os
import socket
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any, cast

import asyncpg
import boto3
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.metrics import Metrics, publish_forever
from app.models import Book, BookCreate, Comparison, ReleaseInfo
from app.pipeline import Live, Pipeline
from app.prices import LOCAL_FILE, Prices, load_prices
from app.simulator import ASSETS, Asset, Simulation, SimulationParams, simulate
from app.storage import InMemoryStorage, PostgresStorage, Storage

STATIC = Path(__file__).parent / "static"
REVALIDATE = {"Cache-Control": "no-cache"}
# Called by machines all day. Counting them would hide the people.
UNCOUNTED_PATHS = {"/health", "/healthz", "/info", "/live"}
MAX_ID = 2**31 - 1  # PostgreSQL SERIAL


def environment_name() -> str:
    return os.getenv("APP_ENVIRONMENT") or "local"


@asynccontextmanager
async def metrics_publisher(metrics: Metrics) -> AsyncIterator[None]:
    namespace = os.getenv("METRICS_NAMESPACE")
    if not namespace:
        yield
        return
    # Created here, not in the task, so a wrong setup stops the deployment instead of hiding.
    client = boto3.client("cloudwatch")
    task = asyncio.create_task(publish_forever(client, metrics, namespace, environment_name()))
    yield
    task.cancel()


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    # Loaded once. If the file cannot be read, the app does not start, so Kubernetes
    # keeps the previous version running.
    application.state.prices = load_prices(os.getenv("PRICES_URI") or LOCAL_FILE)
    url = os.getenv("DATABASE_URL")
    if not url:
        async with metrics_publisher(application.state.metrics):
            yield
        return
    async with asyncpg.create_pool(url) as pool, metrics_publisher(application.state.metrics):
        storage = PostgresStorage(pool)
        await storage.init_schema()
        application.state.storage = storage
        yield


app = FastAPI(
    title="Hindsight",
    description="Compare simple ways to invest, on real prices from 2020 to 2025.",
    version="2.1.0",
    lifespan=lifespan,
    docs_url=None,  # served below, with a way back to the app
)
app.state.storage = InMemoryStorage()
app.state.metrics = Metrics()
app.state.pipeline = Pipeline()


@app.middleware("http")
async def record_request(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    started = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        if request.url.path not in UNCOUNTED_PATHS:
            request.app.state.metrics.record(time.perf_counter() - started, status_code)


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
    if not 0 < book_id <= MAX_ID:
        raise not_found(book_id)
    return book_id


StorageDep = Annotated[Storage, Depends(get_storage)]
PricesDep = Annotated[Prices, Depends(get_prices)]
BookId = Annotated[int, Depends(existing_id_range)]


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(STATIC / "index.html", headers=REVALIDATE)


@app.get("/docs", include_in_schema=False)
async def docs() -> HTMLResponse:
    page = get_swagger_ui_html(
        openapi_url="/openapi.json",
        title="Hindsight: API",
        swagger_favicon_url="/static/favicon.svg",
    )
    link = (
        '<body style="margin: 0"><p style="margin: 0; padding: 1rem 1.5rem; background: #0c2b21; '
        'font: 1rem Arial, sans-serif"><a href="/" style="color: #f7f0dc">Back to the app</a></p>'
    )
    return HTMLResponse(bytes(page.body).decode().replace("<body>", link, 1))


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
        environment=environment_name(),
        pod=socket.gethostname(),
        prices_from=prices.source,
        prices_until=prices.dates[-1],
    )


@app.get("/live", tags=["operations"])
async def live(request: Request) -> Live:
    """Say what the pipeline is doing now, and which commit runs in each environment."""
    return await cast(Pipeline, request.app.state.pipeline).read()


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


@app.get("/comparisons", tags=["simulator"])
async def list_comparisons(storage: StorageDep) -> Sequence[Comparison]:
    """List the latest saved comparisons, newest first."""
    return await storage.list_comparisons()


@app.post("/comparisons", status_code=status.HTTP_201_CREATED, tags=["simulator"])
async def save_comparison(data: SimulationParams, storage: StorageDep) -> Comparison:
    """Save one comparison. Saving it again moves it to the top."""
    return await storage.save_comparison(data)


@app.delete(
    "/comparisons/{comparison_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["simulator"]
)
async def delete_comparison(comparison_id: int, storage: StorageDep) -> Response:
    if not 0 < comparison_id <= MAX_ID or not await storage.delete_comparison(comparison_id):
        raise HTTPException(status_code=404, detail=f"no comparison with id {comparison_id}")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
