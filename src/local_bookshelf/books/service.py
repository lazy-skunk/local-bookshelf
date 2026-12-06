import logging
import re
from collections.abc import Sequence
from enum import Enum, auto
from typing import Literal, TypedDict
from unicodedata import normalize

from local_bookshelf.books.database import Database
from local_bookshelf.books.isbn import normalize_isbn
from local_bookshelf.books.ndl import lookup_isbn
from local_bookshelf.books.search import Embedder, keyword_books, rank_books

logger = logging.getLogger(__name__)

SearchMode = Literal["keyword", "semantic"]


class BookSummary(TypedDict):
    isbn: str
    title: str
    year: int
    similarity: float | None


class BookFailure(Enum):
    INVALID_ISBN = auto()
    NOT_FOUND = auto()
    ALREADY_REGISTERED = auto()
    LOOKUP_FAILED = auto()
    SEARCH_FAILED = auto()


class BookError(Exception):
    def __init__(self, reason: BookFailure, message: str) -> None:
        super().__init__(message)
        self.reason = reason


def _publication_order(book: dict[str, str]) -> tuple[int, int]:
    publication_date = normalize("NFKC", book["publicationDate"]).strip()
    date_match = re.match(
        r"^(?P<year>[0-9]{4})(?![0-9])"
        r"(?:\s*[.年/-]\s*(?P<month>[0-9]{1,2}))?",
        publication_date,
    )

    if date_match is None:
        return (0, 0)

    year = int(date_match["year"])
    month = int(date_match["month"] or 0)

    return (year, month if 1 <= month <= 12 else 0)


def search_books(
    database: Database,
    embedder: Embedder,
    query: str = "",
    search_mode: SearchMode = "keyword",
) -> list[BookSummary]:
    query = query.strip()
    books = sorted(database.books(), key=_publication_order, reverse=True)
    ranked: Sequence[tuple[dict[str, str], float | None]]
    if query and search_mode == "semantic":
        try:
            ranked = rank_books(query, books, database, embedder)
        except Exception as error:
            logger.exception("Semantic search failed")
            raise BookError(
                BookFailure.SEARCH_FAILED,
                "意味検索に失敗しました。"
                "モデルの取得先への接続を確認してください。",
            ) from error
    else:
        if query:
            books = keyword_books(query, books)
        ranked = [(book, None) for book in books]

    summaries = []
    for book, similarity in ranked:
        year, _month = _publication_order(book)
        summaries.append(
            BookSummary(
                isbn=book["isbn"],
                title=book["title"],
                year=year,
                similarity=similarity,
            )
        )
    return summaries


def register_book(value: str, database: Database) -> str:
    try:
        isbn = normalize_isbn(value.strip())
    except ValueError as error:
        raise BookError(BookFailure.INVALID_ISBN, str(error)) from error

    duplicate = BookError(
        BookFailure.ALREADY_REGISTERED,
        "同じ ISBN の書籍が登録されています。",
    )
    if database.contains_book(isbn):
        raise duplicate

    try:
        result = lookup_isbn(isbn)
    except Exception as error:
        logger.exception("ISBN lookup failed")
        raise BookError(
            BookFailure.LOOKUP_FAILED,
            "書誌情報を取得できませんでした。時間を置いて再試行してください。",
        ) from error

    if result is None:
        raise BookError(
            BookFailure.NOT_FOUND, "該当する書籍が見つかりませんでした。"
        )
    if not database.save(isbn, result["sourceXml"]):
        raise duplicate

    return isbn


def get_book(isbn: str, database: Database) -> dict[str, str]:
    book = database.book(isbn)

    if book is None:
        raise BookError(BookFailure.NOT_FOUND, "書籍が見つかりませんでした。")

    return book


def remove_book(isbn: str, database: Database) -> None:
    database.remove(isbn)
