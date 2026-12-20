from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from local_bookshelf.domain.models import Book
from local_bookshelf.infrastructure.embedder import EmbeddingError


@pytest.mark.parametrize("path", ["/books", "/api/books"])
def test_registration_prepares_document_once(
    client: TestClient, book: Book, embedder: MagicMock, path: str
) -> None:
    payload = {"isbn": book.isbn}
    if path == "/books":
        response = client.post(path, data=payload, follow_redirects=False)
        assert response.status_code == 303
    else:
        response = client.post(path, json=payload)
        assert response.status_code == 201

    embedder.embed.assert_called_once_with(
        f"検索文書: {book.title}\n{book.metadata_text}"
    )
    embedder.embed.reset_mock()
    result = client.get(
        "/api/books", params={"query": "設計", "search_mode": "semantic"}
    )
    assert result.json()[0]["isbn"] == book.isbn
    embedder.embed.assert_called_once_with("検索クエリ: 設計")


def test_search_retries_failed_background_embedding(
    client: TestClient, book: Book, embedder: MagicMock
) -> None:
    embedder.embed.side_effect = EmbeddingError
    assert (
        client.post("/api/books", json={"isbn": book.isbn}).status_code == 201
    )
    assert client.get("/api/books").json()[0]["isbn"] == book.isbn
    embedder.embed.side_effect = None
    embedder.embed.reset_mock()
    response = client.get(
        "/api/books", params={"query": "設計", "search_mode": "semantic"}
    )
    assert response.json()[0]["similarity"] == 1.0
    assert embedder.embed.call_count == 2
