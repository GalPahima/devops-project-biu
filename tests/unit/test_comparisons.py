from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.main import app, get_storage
from app.storage import InMemoryStorage

SAVED = {"asset": "world", "from_year": 2021, "to_year": 2023, "amount": 5000}


@pytest.fixture
def client() -> Iterator[TestClient]:
    storage = InMemoryStorage()
    app.dependency_overrides[get_storage] = lambda: storage
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_saved_comparisons_are_listed_newest_first(client: TestClient) -> None:
    first = client.post("/comparisons", json=SAVED)
    assert first.status_code == 201
    assert first.json().items() >= SAVED.items()
    client.post("/comparisons", json={**SAVED, "asset": "sp500"})
    assert [c["asset"] for c in client.get("/comparisons").json()] == ["sp500", "world"]


def test_saving_the_same_comparison_again_moves_it_to_the_top(client: TestClient) -> None:
    client.post("/comparisons", json=SAVED)
    client.post("/comparisons", json={**SAVED, "asset": "sp500"})
    client.post("/comparisons", json=SAVED)
    assert [c["asset"] for c in client.get("/comparisons").json()] == ["world", "sp500"]


def test_only_the_newest_twelve_are_listed(client: TestClient) -> None:
    for amount in range(1000, 1015):
        client.post("/comparisons", json={**SAVED, "amount": amount})
    amounts = [c["amount"] for c in client.get("/comparisons").json()]
    assert amounts == list(range(1014, 1002, -1))


def test_deleting_a_comparison(client: TestClient) -> None:
    saved = client.post("/comparisons", json=SAVED).json()
    assert client.delete(f"/comparisons/{saved['id']}").status_code == 204
    assert client.get("/comparisons").json() == []
    assert client.delete(f"/comparisons/{saved['id']}").status_code == 404
    assert client.delete("/comparisons/99999999999").status_code == 404


def test_an_invalid_comparison_is_not_saved(client: TestClient) -> None:
    assert client.post("/comparisons", json={**SAVED, "asset": "bitcoin"}).status_code == 422
    assert client.get("/comparisons").json() == []
