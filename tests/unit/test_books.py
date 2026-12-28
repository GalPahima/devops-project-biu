from collections.abc import Iterator
from datetime import date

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


@pytest.mark.parametrize("path", ["/healthz", "/health"])
def test_health(client: TestClient, path: str) -> None:
    r = client.get(path)
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_list_empty(client: TestClient) -> None:
    assert client.get("/books").json() == []


def test_add_and_get(client: TestClient) -> None:
    r = client.post("/books", json={"title": "Dune", "author": "Frank Herbert", "year": 1965})
    assert r.status_code == 201
    assert r.headers["location"] == "/books/1"
    book = r.json()
    assert book == {
        "id": 1,
        "title": "Dune",
        "author": "Frank Herbert",
        "year": 1965,
        "read": False,
    }
    assert client.get("/books/1").json() == book
    assert client.get("/books").json() == [book]


def test_put_replaces_the_whole_book(client: TestClient) -> None:
    client.post("/books", json={"title": "Dune", "author": "F", "year": 1965, "read": True})
    r = client.put("/books/1", json={"id": 7, "title": "Dune", "author": "Frank Herbert"})
    assert r.status_code == 200
    assert r.json() == {
        "id": 1,
        "title": "Dune",
        "author": "Frank Herbert",
        "year": None,
        "read": False,
    }
    assert client.get("/books/1").json() == r.json()


def test_deleted_id_is_not_reused(client: TestClient) -> None:
    book = {"title": "Dune", "author": "Frank Herbert"}
    client.post("/books", json=book)
    client.delete("/books/1")
    assert client.post("/books", json=book).json()["id"] == 2


@pytest.mark.parametrize("book_id", [99, 0, 99999999999])
def test_missing_book_returns_404(client: TestClient, book_id: int) -> None:
    url = f"/books/{book_id}"
    replacement = {"title": "Dune", "author": "Frank Herbert"}
    for r in (client.get(url), client.put(url, json=replacement), client.delete(url)):
        assert r.status_code == 404
        assert r.json() == {"detail": f"no book with id {book_id}"}


def test_delete(client: TestClient) -> None:
    client.post("/books", json={"title": "Dune", "author": "Frank Herbert"})
    assert client.delete("/books/1").status_code == 204
    assert client.get("/books/1").status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"title": "", "author": "X"},
        {"title": "X"},
        {"title": "X", "author": ""},
        {"title": "A" * 201, "author": "X"},
        {"title": "X", "author": "A" * 101},
        {"title": "X", "author": "X", "year": -1},
        {"title": "X", "author": "X", "year": date.today().year + 1},
        {"title": "X", "author": "X", "year": "1965"},
        {"title": "X", "author": "X", "read": "yes"},
    ],
)
def test_invalid_payload_returns_422(client: TestClient, payload: dict[str, object]) -> None:
    client.post("/books", json={"title": "Dune", "author": "Frank Herbert"})
    assert client.post("/books", json=payload).status_code == 422
    assert client.put("/books/1", json=payload).status_code == 422


def test_body_that_is_not_json_returns_422(client: TestClient) -> None:
    assert client.post("/books", content="title=Dune").status_code == 422
