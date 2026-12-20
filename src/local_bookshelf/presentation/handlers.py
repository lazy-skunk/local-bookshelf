from http import HTTPStatus
from pathlib import Path

from fastapi import BackgroundTasks, Request, Response
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.routing import APIRoute
from fastapi.templating import Jinja2Templates

from local_bookshelf.business.book_service import BookService
from local_bookshelf.business.search_service import SearchService
from local_bookshelf.domain.exceptions import (
    BookAlreadyExistsError,
    BookError,
    BookLookupError,
    BookLookupTimeoutError,
    BookLookupUnavailableError,
    BookNotFoundError,
    BookSearchError,
    InvalidIsbnError,
)
from local_bookshelf.domain.models import Book

templates = Jinja2Templates(
    directory=Path(__file__).resolve().parents[1] / "templates"
)


_ERROR_STATUS: dict[type[BookError], HTTPStatus] = {
    InvalidIsbnError: HTTPStatus.BAD_REQUEST,
    BookNotFoundError: HTTPStatus.NOT_FOUND,
    BookAlreadyExistsError: HTTPStatus.CONFLICT,
    BookLookupError: HTTPStatus.BAD_GATEWAY,
    BookLookupTimeoutError: HTTPStatus.GATEWAY_TIMEOUT,
    BookLookupUnavailableError: HTTPStatus.SERVICE_UNAVAILABLE,
    BookSearchError: HTTPStatus.SERVICE_UNAVAILABLE,
}


def error_status(error: BookError) -> HTTPStatus:
    return _ERROR_STATUS[type(error)]


def _is_page_route(request: Request) -> bool:
    route = request.scope.get("route")
    return isinstance(route, APIRoute) and route.response_class is HTMLResponse


async def handle_book_error(request: Request, error: Exception) -> Response:
    if not isinstance(error, BookError):
        raise error
    status = error_status(error)
    if _is_page_route(request):
        return templates.TemplateResponse(
            request, "error.html", {"message": str(error)}, status_code=status
        )
    return JSONResponse({"detail": str(error)}, status_code=status)


async def handle_validation_error(
    request: Request, error: Exception
) -> Response:
    if not isinstance(error, RequestValidationError):
        raise error
    if _is_page_route(request):
        return templates.TemplateResponse(
            request,
            "error.html",
            {"message": "入力内容を確認してください。"},
            status_code=HTTPStatus.UNPROCESSABLE_CONTENT,
        )
    return await request_validation_exception_handler(request, error)


def register_book(
    isbn: str,
    service: BookService,
    search: SearchService,
    tasks: BackgroundTasks,
) -> Book:
    book = service.register(isbn)
    tasks.add_task(search.prepare_embeddings, book)
    return book
