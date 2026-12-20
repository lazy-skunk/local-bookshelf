from collections.abc import Callable
from unittest.mock import MagicMock

import pytest
from pytest_mock import MockerFixture

from local_bookshelf.domain.models import Book


@pytest.fixture
def book(
    bibliographic_record: Callable[..., Book], mocker: MockerFixture
) -> Book:
    record = bibliographic_record()
    mocker.patch(
        "local_bookshelf.infrastructure.ndl.client.NdlClient.lookup",
        return_value=record,
    )
    return record


@pytest.fixture
def registered_book(repository: MagicMock, book: Book) -> Book:
    repository.save(book)
    return book
