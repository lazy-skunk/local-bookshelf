from http import HTTPStatus

from fastapi import Request
from fastapi.responses import JSONResponse

from local_bookshelf.books.service import BookError, BookFailure

BOOK_ERROR_STATUS = {
    BookFailure.INVALID_ISBN: HTTPStatus.BAD_REQUEST,
    BookFailure.NOT_FOUND: HTTPStatus.NOT_FOUND,
    BookFailure.ALREADY_REGISTERED: HTTPStatus.CONFLICT,
    BookFailure.LOOKUP_FAILED: HTTPStatus.BAD_GATEWAY,
    BookFailure.SEARCH_FAILED: HTTPStatus.SERVICE_UNAVAILABLE,
}


async def handle_book_error(
    _request: Request, error: Exception
) -> JSONResponse:
    assert isinstance(error, BookError)
    return JSONResponse(
        {"detail": str(error)}, status_code=BOOK_ERROR_STATUS[error.reason]
    )
