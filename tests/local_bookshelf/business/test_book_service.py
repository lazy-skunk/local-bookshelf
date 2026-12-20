import pytest

from local_bookshelf.business.book_service import _normalize_isbn

_ISBN = "9784000103435"


@pytest.mark.parametrize(
    ("isbn", "expected"),
    [
        ("９７８４０００１０３４３５", _ISBN),
        ("978-4-00-010343-5", _ISBN),
        ("4-00-010343-1", _ISBN),
        ("0-8044-2957-x", "9780804429573"),
    ],
)
def test_normalize_isbn_canonicalizes_input(isbn: str, expected: str) -> None:
    normalized = _normalize_isbn(isbn)

    assert normalized == expected


@pytest.mark.parametrize("isbn", ["9784000103436", "4-00-010343-2", "123"])
def test_normalize_isbn_rejects_invalid_input(isbn: str) -> None:
    with pytest.raises(ValueError):
        _normalize_isbn(isbn)
