from collections.abc import Callable

import pytest

from local_bookshelf.domain.models import Book


@pytest.mark.parametrize(
    ("date", "expected"),
    [
        ("２０２４年３月", (2024, 3)),
        ("2020", (2020, 0)),
        ("2023-13", (2023, 0)),
        ("不明", (0, 0)),
    ],
)
def test_publication_order(
    bibliographic_record: Callable[..., Book],
    date: str,
    expected: tuple[int, int],
) -> None:
    assert bibliographic_record(date=date).publication_order == expected
