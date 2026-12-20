import logging
import re
from unicodedata import normalize

from local_bookshelf.domain.exceptions import (
    BookAlreadyExistsError,
    BookLookupError,
    BookLookupTimeoutError,
    BookLookupUnavailableError,
    BookNotFoundError,
    InvalidIsbnError,
)
from local_bookshelf.domain.models import Book
from local_bookshelf.infrastructure.ndl.client import (
    NdlClient,
    NdlLookupError,
    NdlTimeoutError,
    NdlUnavailableError,
)
from local_bookshelf.infrastructure.repository import (
    BookRepository,
)

_logger = logging.getLogger(__name__)


def _isbn13_sum(value: str) -> int:
    return sum(
        int(digit) * (3 if index % 2 else 1)
        for index, digit in enumerate(value)
    )


def _normalize_isbn(value: str) -> str:
    isbn = re.sub(r"[\s-]", "", normalize("NFKC", value)).upper()

    if re.fullmatch(r"[0-9]{9}[0-9X]", isbn):
        weighted_sum = sum(
            (10 if digit == "X" else int(digit)) * (10 - index)
            for index, digit in enumerate(isbn)
        )
        if weighted_sum % 11 == 0:
            isbn13_body = "978" + isbn[:-1]
            return isbn13_body + str(-_isbn13_sum(isbn13_body) % 10)

    if re.fullmatch(r"97[89][0-9]{10}", isbn) and _isbn13_sum(isbn) % 10 == 0:
        return isbn

    raise ValueError("ISBN が不正です。")


class BookService:
    def __init__(
        self,
        repository: BookRepository,
        client: NdlClient,
    ) -> None:
        self._repository = repository
        self._client = client

    def register(self, value: str) -> Book:
        _logger.info("Book registration started")
        try:
            isbn = _normalize_isbn(value)
        except ValueError as error:
            _logger.info("Registration rejected (invalid ISBN)")
            raise InvalidIsbnError(str(error)) from error

        duplicate = BookAlreadyExistsError(
            "同じ ISBN の書籍が登録されています。",
        )
        if self._repository.contains_book(isbn):
            _logger.info("Registration skipped (duplicate ISBN)")
            raise duplicate

        result = self._lookup(isbn)
        if not self._repository.save(result):
            raise duplicate

        return result

    def _lookup(self, isbn: str) -> Book:
        try:
            _logger.info("NDL lookup started")
            result = self._client.lookup(isbn)
        except NdlTimeoutError as error:
            _logger.warning("NDL lookup timed out")
            raise BookLookupTimeoutError(
                "書誌情報の取得がタイムアウトしました。時間を置いて再試行してください。"
            ) from error
        except NdlUnavailableError as error:
            _logger.warning("NDL service unavailable")
            raise BookLookupUnavailableError(
                "現在、国立国会図書館サーチを利用できません。時間を置いて再試行してください。"
            ) from error
        except NdlLookupError as error:
            _logger.exception("ISBN lookup failed")
            raise BookLookupError(
                "書誌情報を取得できませんでした。時間を置いて再試行してください。",
            ) from error

        if result is None:
            _logger.info("NDL lookup returned no matching book")
            raise BookNotFoundError("該当する書籍が見つかりませんでした。")
        _logger.info("NDL lookup found a matching book")
        return result

    def get(self, isbn: str) -> Book:
        book = self._repository.book(isbn)

        if book is None:
            raise BookNotFoundError("書籍が見つかりませんでした。")

        return book

    def remove(self, isbn: str) -> None:
        self._repository.remove(isbn)
