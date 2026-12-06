from collections.abc import Callable

from pytest_mock import MockerFixture

from local_bookshelf.books.database import Database
from local_bookshelf.books.search import Embedder
from local_bookshelf.books.service import search_books


def test_search_books_defaults_to_newest_publication_first(
    database: Database,
    bibliographic_record: Callable[..., dict[str, str]],
    mocker: MockerFixture,
) -> None:
    older = bibliographic_record("9780804429573", "旧版", date="2026.1")
    newer = bibliographic_record(date="2026.9")
    database.save(older["isbn"], older["sourceXml"])
    database.save(newer["isbn"], newer["sourceXml"])
    embedder = mocker.create_autospec(Embedder, instance=True)

    results = search_books(database, embedder)

    assert [book["isbn"] for book in results] == [newer["isbn"], older["isbn"]]
