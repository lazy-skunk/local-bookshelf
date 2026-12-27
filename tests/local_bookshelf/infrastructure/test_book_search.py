import os
from collections.abc import Callable, Iterator
from contextlib import nullcontext

import psycopg
import pytest
from psycopg.rows import DictRow, dict_row
from pytest_mock import MockerFixture

from local_bookshelf.domain.models import Book
from local_bookshelf.infrastructure.database import Database
from local_bookshelf.infrastructure.repository import BookRepository


@pytest.fixture
def legacy_database(mocker: MockerFixture) -> Iterator[Database]:
    dsn = os.getenv("BOOKS_TEST_DSN")
    if not dsn:
        pytest.skip("Set BOOKS_TEST_DSN for PostgreSQL integration tests")
    with psycopg.Connection[DictRow].connect(
        dsn, row_factory=dict_row
    ) as connection:
        connection.execute("SET search_path TO pg_temp")
        connection.execute(
            "CREATE TEMP TABLE books (isbn TEXT PRIMARY KEY, "
            "source_xml TEXT NOT NULL)"
        )
        mocker.patch.object(
            Database, "connect", return_value=nullcontext(connection)
        )
        yield Database(mocker.Mock())


def test_existing_and_new_books_round_trip_from_xml(
    legacy_database: Database,
    bibliographic_record: Callable[..., Book],
) -> None:
    db = legacy_database
    old = bibliographic_record(title="ＡＢＣ設計", date="2020-01")
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO books VALUES (%s, %s)", (old.isbn, old.source_xml)
        )
    db.initialize()
    db.initialize()
    repo = BookRepository(db)
    assert repo.book(old.isbn) == old
    recent = bibliographic_record("9780804429573", "新しい本", "2020-12")
    assert repo.save(recent)
    assert not repo.save(old)
    assert {book.isbn: book for book in repo.books()} == {
        old.isbn: old,
        recent.isbn: recent,
    }
    with db.connect() as conn:
        assert conn.execute(
            "SELECT * FROM books WHERE isbn = %s", (recent.isbn,)
        ).fetchone() == {"isbn": recent.isbn, "source_xml": recent.source_xml}
