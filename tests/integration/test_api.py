import os

import httpx
import pytest

BASE_URL = os.getenv("BASE_URL", "")
pytestmark = pytest.mark.skipif(not BASE_URL, reason="BASE_URL not set")


def test_book_lifecycle() -> None:
    with httpx.Client(base_url=BASE_URL) as client:
        created = client.post(
            "/books", json={"title": "Dune", "author": "Frank Herbert", "year": 1965}
        )
        assert created.status_code == 201
        url = created.headers["location"]
        assert client.get(url).json() == created.json()
        assert created.json() in client.get("/books").json()

        replaced = client.put(url, json={"title": "Dune", "author": "Frank Herbert", "read": True})
        assert replaced.status_code == 200
        assert replaced.json() == {**created.json(), "year": None, "read": True}
        assert client.get(url).json() == replaced.json()

        assert client.delete(url).status_code == 204
        assert client.get(url).status_code == 404
        assert client.get("/books/99999999999").status_code == 404


def test_app_routes() -> None:
    with httpx.Client(base_url=BASE_URL) as client:
        assert client.get("/healthz").json() == {"status": "ok"}
        assert "Paper Edge" in client.get("/").text
        assert client.get("/info").json()["commit"] != "dev"
        asset = client.get("/assets").json()[0]["id"]
        result = client.get("/simulate", params={"asset": asset, "from_year": 2023}).json()
        assert [outcome["id"] for outcome in result["outcomes"]] == ["once", "monthly", "mix"]
        assert result["months"] == 36
