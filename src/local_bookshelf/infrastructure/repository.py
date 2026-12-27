import logging
from collections.abc import Generator
from contextlib import contextmanager

import psycopg
from psycopg.rows import DictRow

from local_bookshelf.domain.models import Book
from local_bookshelf.infrastructure.database import Database
from local_bookshelf.infrastructure.ndl.parser import parse_isbn_response

_logger = logging.getLogger(__name__)


class BookRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    def books(self) -> list[Book]:
        with self._database.connect() as connection:
            rows = connection.execute(
                "SELECT isbn, source_xml FROM books"
            ).fetchall()

        books = [self._parse_book(row) for row in rows]
        _logger.debug(f"Books loaded: {len(books)}")
        return books

    def contains_book(self, isbn: str) -> bool:
        with self._database.connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM books WHERE isbn = %s", (isbn,)
            ).fetchone()
        return row is not None

    def book(self, isbn: str) -> Book | None:
        with self._database.connect() as connection:
            row = connection.execute(
                "SELECT isbn, source_xml FROM books WHERE isbn = %s", (isbn,)
            ).fetchone()

        if row is None:
            _logger.warning("Book missing")
            return None

        book = self._parse_book(row)
        _logger.info("Book loaded")
        return book

    @staticmethod
    def _parse_book(row: DictRow) -> Book:
        book = parse_isbn_response(row["source_xml"], row["isbn"])
        if book is None:
            raise ValueError(f"Missing bibliographic record: {row['isbn']}")
        return book

    def save(self, book: Book) -> bool:
        _logger.info("Saving book")
        with self._database.connect() as connection:
            saved = (
                connection.execute(
                    "INSERT INTO books (isbn, source_xml) VALUES (%s, %s) "
                    "ON CONFLICT (isbn) DO NOTHING",
                    (book.isbn, book.source_xml),
                ).rowcount
                == 1
            )

        if saved:
            _logger.info("Book saved")
        else:
            _logger.warning("Book already exists")
        return saved

    def remove(self, isbn: str) -> None:
        _logger.info("Deleting book")
        with self._database.connect() as connection:
            deleted_count = connection.execute(
                "DELETE FROM books WHERE isbn = %s", (isbn,)
            ).rowcount

        _logger.info(f"Books deleted: {deleted_count}")


class EmbeddingCacheError(Exception):
    pass


class EmbeddingRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    @contextmanager
    def _connect(self) -> Generator[psycopg.Connection[DictRow]]:
        try:
            with self._database.connect() as connection:
                yield connection
        except psycopg.Error as error:
            raise EmbeddingCacheError from error

    def embeddings(self, keys: list[str]) -> dict[str, list[float]]:
        if not keys:
            return {}
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT key, vector FROM embeddings WHERE key = ANY(%s)",
                (keys,),
            ).fetchall()
        return {row["key"]: row["vector"] for row in rows}

    def save_embedding(self, key: str, vector: list[float]) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO embeddings (key, vector) VALUES (%s, %s) "
                "ON CONFLICT DO NOTHING",
                (key, vector),
            )
