from collections.abc import Callable, Iterator
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from pytest_mock import MockerFixture

from local_bookshelf.domain.models import Book
from local_bookshelf.infrastructure.embedder import Embedder
from local_bookshelf.infrastructure.ndl.parser import (
    _NAMESPACES,
    parse_isbn_response,
)
from local_bookshelf.infrastructure.repository import (
    BookRepository,
    EmbeddingRepository,
)
from local_bookshelf.main import create_app
from local_bookshelf.presentation.dependencies import _get_embedder


@pytest.fixture
def embedding_cache(mocker: MockerFixture) -> MagicMock:
    vectors: dict[str, list[float]] = {}
    cache = mocker.create_autospec(EmbeddingRepository, instance=True)
    cache.embeddings.side_effect = lambda keys: {
        key: vectors[key] for key in keys if key in vectors
    }
    cache.save_embedding.side_effect = vectors.__setitem__
    return cache


@pytest.fixture
def bibliographic_record() -> Callable[..., Book]:
    def make_record(
        isbn: str = "9784000103435", title: str = "設計", date: str = "2026.9"
    ) -> Book:
        xml = f"""
        <response><records><record><recordData>
          <rdf:RDF xmlns:rdf="{_NAMESPACES["rdf"]}"
                   xmlns:dcndl="{_NAMESPACES["dcndl"]}"
                   xmlns:dcterms="{_NAMESPACES["dcterms"]}">
            <dcndl:BibResource>
              <dcterms:title>{title}</dcterms:title>
              <dcterms:date>{date}</dcterms:date>
            </dcndl:BibResource>
          </rdf:RDF>
        </recordData></record></records></response>
        """

        book = parse_isbn_response(xml, isbn)
        assert book is not None
        return book

    return make_record


@pytest.fixture
def mock_database(
    monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture
) -> None:
    for key in ("HOST", "USER", "PASSWORD", "DB"):
        monkeypatch.setenv(f"POSTGRES_{key}", "test")
    mocker.patch("local_bookshelf.main.Database", autospec=True)


@pytest.fixture
def repository(mocker: MockerFixture, embedding_cache: MagicMock) -> MagicMock:
    books: dict[str, Book] = {}

    def save(book: Book) -> bool:
        books[book.isbn] = book
        return True

    repository = mocker.create_autospec(BookRepository, instance=True)
    repository.books.side_effect = lambda: list(books.values())
    repository.book.side_effect = books.get
    repository.contains_book.side_effect = books.__contains__
    repository.save.side_effect = save
    repository.remove.side_effect = books.pop
    mocker.patch(
        "local_bookshelf.presentation.dependencies.BookRepository",
        return_value=repository,
    )
    mocker.patch(
        "local_bookshelf.presentation.dependencies.EmbeddingRepository",
        return_value=embedding_cache,
    )
    return repository


@pytest.fixture
def embedder(mocker: MockerFixture) -> MagicMock:
    embedder = mocker.create_autospec(Embedder, instance=True)
    embedder.chunks.side_effect = lambda text: iter((text,))
    embedder.embed.return_value = [1.0, 0.0]

    return embedder


@pytest.fixture
def client(
    mock_database: None,
    repository: MagicMock,
    embedder: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[TestClient]:
    monkeypatch.setenv("BOOKS_API_TOKEN", "test-token")

    app = create_app()

    app.dependency_overrides[_get_embedder] = lambda: embedder

    with TestClient(app, base_url="http://localhost") as client:
        client.headers["Authorization"] = "Bearer test-token"
        yield client
