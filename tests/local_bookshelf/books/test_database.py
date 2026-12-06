from collections.abc import Callable

from local_bookshelf.books.database import Database


def test_sqlite_persists_books(
    database: Database,
    bibliographic_record: Callable[..., dict[str, str]],
) -> None:
    book = bibliographic_record()
    database.save(book["isbn"], book["sourceXml"])

    stored_book = Database().book(book["isbn"])

    assert stored_book == book


def test_sqlite_persists_embeddings(database: Database) -> None:
    database.save_embedding("cached", [1.0])

    stored_embedding = Database().embedding("cached")

    assert stored_embedding == [1.0]
