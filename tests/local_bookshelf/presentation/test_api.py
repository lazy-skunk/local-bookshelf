from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from pytest_mock import MockerFixture

from local_bookshelf.domain.models import Book


def test_api_rejects_duplicate_book_without_ndl_lookup(
    client: TestClient,
    registered_book: Book,
    mocker: MockerFixture,
) -> None:
    lookup = mocker.patch(
        "local_bookshelf.infrastructure.ndl.client.NdlClient.lookup"
    )

    response = client.post("/api/books", json={"isbn": registered_book.isbn})

    assert response.status_code == 409
    lookup.assert_not_called()


def test_cross_origin_delete_preserves_book(
    client: TestClient, registered_book: Book
) -> None:
    path = f"/api/books/{registered_book.isbn}"

    response = client.delete(path, headers={"Origin": "http://other.test"})

    assert response.status_code == 403
    assert client.get(path).status_code == 200


def test_api_deletes_book_without_response_body(
    client: TestClient, registered_book: Book
) -> None:
    path = f"/api/books/{registered_book.isbn}"

    response = client.delete(path, headers={"Origin": "http://localhost"})

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(path).status_code == 404


def test_semantic_failure_returns_unavailable(
    client: TestClient, registered_book: Book, embedder: MagicMock
) -> None:
    from local_bookshelf.infrastructure.embedder import EmbeddingError

    embedder.embed.side_effect = EmbeddingError
    response = client.get("/api/books?query=test&search_mode=semantic")
    assert response.status_code == 503
    assert "意味検索" in response.json()["detail"]
