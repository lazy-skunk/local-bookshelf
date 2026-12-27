from collections.abc import Callable
from unittest.mock import MagicMock

import psycopg
import pytest
from pytest_mock import MockerFixture

from local_bookshelf.business.search_service import (
    SearchService,
    _rank_books,
)
from local_bookshelf.domain.exceptions import (
    BookSearchError,
)
from local_bookshelf.domain.models import Book
from local_bookshelf.infrastructure.database import Database
from local_bookshelf.infrastructure.embedder import Embedder
from local_bookshelf.infrastructure.repository import (
    BookRepository,
    EmbeddingCacheError,
    EmbeddingRepository,
)


def test_cache_failure_defers_preparation_and_reports_search_error(
    bibliographic_record: Callable[..., Book], mocker: MockerFixture
) -> None:
    book = bibliographic_record()
    database = mocker.create_autospec(Database, instance=True)
    database.connect.side_effect = psycopg.OperationalError()
    repository = mocker.create_autospec(BookRepository, instance=True)
    repository.books.return_value = [book]
    embedder = mocker.create_autospec(Embedder, instance=True)
    embedder.chunks.return_value = ["設計"]
    service = SearchService(
        repository,
        embedder,
        EmbeddingRepository(database),
    )

    service.prepare_embeddings(book)
    database.connect.assert_called_once()
    with pytest.raises(BookSearchError) as exc:
        service.search("設計", "semantic")
    assert isinstance(exc.value.__cause__, EmbeddingCacheError)


@pytest.mark.parametrize(
    ("query", "expected_indices"),
    [
        ("ａｂｃ　設計", [1]),
        ("9784000103435", [1]),
        ("設計", [0, 1]),
        ("設計 数学", []),
    ],
)
def test_keyword_books_requires_all_normalized_terms(
    bibliographic_record: Callable[..., Book],
    repository: MagicMock,
    embedder: MagicMock,
    embedding_cache: MagicMock,
    query: str,
    expected_indices: list[int],
) -> None:
    books = [
        bibliographic_record("9780804429573", "設計"),
        bibliographic_record(title="ＡＢＣ設計"),
    ]
    for book in books:
        repository.save(book)
    results = SearchService(repository, embedder, embedding_cache).search(
        query
    )
    assert [b.isbn for b in results] == [
        books[i].isbn for i in expected_indices
    ]


@pytest.fixture
def ranked_books(
    bibliographic_record: Callable[..., Book],
) -> list[Book]:
    return [
        bibliographic_record("9780804429573", "数学"),
        bibliographic_record(),
    ]


@pytest.fixture
def embedder(mocker: MockerFixture) -> MagicMock:
    model = mocker.create_autospec(Embedder, instance=True)
    model.chunks.side_effect = lambda text: iter((text,))
    model.embed.side_effect = lambda text: (
        [1.0, 0.0] if "設計" in text else [0.0, 1.0]
    )
    return model


def test_rank_books_orders_by_similarity_and_reuses_embeddings(
    embedding_cache: MagicMock,
    ranked_books: list[Book],
    embedder: MagicMock,
) -> None:
    unrelated, relevant = ranked_books
    expected = [(relevant, 1.0), (unrelated, 0.0)]

    assert (
        _rank_books("設計", ranked_books, embedding_cache, embedder)
        == expected
    )

    embedder.embed.reset_mock()
    assert (
        _rank_books("設計", ranked_books, embedding_cache, embedder)
        == expected
    )
    embedder.embed.assert_called_once_with("検索クエリ: 設計")


def test_batch_reads_distinct_chunks_once(
    embedding_cache: MagicMock,
    ranked_books: list[Book],
    embedder: MagicMock,
) -> None:
    embedder.chunks.side_effect = lambda _: iter(("a", "b", "a"))
    _rank_books("query", ranked_books[:1], embedding_cache, embedder)
    embedding_cache.embeddings.assert_called_once()
    assert len(embedding_cache.embeddings.call_args.args[0]) == 2
    assert embedding_cache.save_embedding.call_count == 2
