import pytest

from local_bookshelf.books.isbn import normalize_isbn

ISBN = "9784000103435"


@pytest.mark.parametrize(
    ("isbn", "expected"),
    [
        ("９７８４０００１０３４３５", ISBN),
        ("978-4-00-010343-5", ISBN),
        ("4-00-010343-1", ISBN),
        ("0-8044-2957-x", "9780804429573"),
    ],
)
def test_normalize_isbn_canonicalizes_input(isbn: str, expected: str) -> None:
    normalized = normalize_isbn(isbn)

    assert normalized == expected


@pytest.mark.parametrize("isbn", ["9784000103436", "4-00-010343-2", "123"])
def test_normalize_isbn_rejects_invalid_input(isbn: str) -> None:
    with pytest.raises(ValueError):
        normalize_isbn(isbn)
