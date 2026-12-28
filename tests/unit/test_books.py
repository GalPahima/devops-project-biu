from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.main import app, get_storage
from app.storage import InMemoryStorage


@pytest.fixture
def client() -> Iterator[TestClient]:
    storage = InMemoryStorage()  # fresh storage per test
    app.dependency_overrides[get_storage] = lambda: storage
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_list_empty(client: TestClient) -> None:
    assert client.get("/books").json() == []


def test_add_and_get(client: TestClient) -> None:
    r = client.post("/books", json={"title": "Dune", "author": "Frank Herbert"})
    assert r.status_code == 201
    book = r.json()
    assert book == {"id": 1, "title": "Dune", "author": "Frank Herbert", "read": False}
    assert client.get("/books/1").json() == book
    assert client.get("/books").json() == [book]


def test_get_missing_returns_404(client: TestClient) -> None:
    assert client.get("/books/99").status_code == 404


def test_delete(client: TestClient) -> None:
    client.post("/books", json={"title": "Dune", "author": "Frank Herbert"})
    assert client.delete("/books/1").status_code == 204
    assert client.get("/books/1").status_code == 404


def test_delete_missing_returns_404(client: TestClient) -> None:
    assert client.delete("/books/99").status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"title": "", "author": "X"},
        {"title": "X"},
        {"title": "X", "author": ""},
        {"title": "A" * 201, "author": "X"},
        {"title": "X", "author": "A" * 101},
    ],
)
def test_invalid_payload_returns_422(client: TestClient, payload: dict[str, str]) -> None:
    assert client.post("/books", json=payload).status_code == 422
