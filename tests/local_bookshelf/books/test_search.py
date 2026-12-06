from collections.abc import Callable
from unittest.mock import MagicMock

import pytest
from pytest_mock import MockerFixture

from local_bookshelf.books.database import Database
from local_bookshelf.books.search import Embedder, keyword_books, rank_books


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
    bibliographic_record: Callable[..., dict[str, str]],
    query: str,
    expected_indices: list[int],
) -> None:
    books = [
        bibliographic_record("9780804429573", "設計"),
        bibliographic_record(title="ＡＢＣ設計"),
    ]
    expected = [books[index] for index in expected_indices]

    matches = keyword_books(query, books)

    assert matches == expected


@pytest.fixture
def ranked_books(
    bibliographic_record: Callable[..., dict[str, str]],
) -> list[dict[str, str]]:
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
    database: Database,
    ranked_books: list[dict[str, str]],
    embedder: MagicMock,
) -> None:
    unrelated, relevant = ranked_books
    expected = [(relevant, 1.0), (unrelated, 0.0)]

    assert rank_books("設計", ranked_books, database, embedder) == expected

    embedder.embed.reset_mock()
    assert rank_books("設計", ranked_books, database, embedder) == expected
    embedder.embed.assert_called_once_with("query: 設計")
