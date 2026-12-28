import os

import httpx
import pytest

BASE_URL = os.getenv("BASE_URL", "")
pytestmark = pytest.mark.skipif(not BASE_URL, reason="BASE_URL not set")


def test_book_lifecycle() -> None:
    with httpx.Client(base_url=BASE_URL) as client:
        created = client.post("/books", json={"title": "Dune", "author": "Frank Herbert"})
        assert created.status_code == 201
        url = f"/books/{created.json()['id']}"
        assert client.get(url).json() == created.json()
        assert client.delete(url).status_code == 204
        assert client.get(url).status_code == 404
