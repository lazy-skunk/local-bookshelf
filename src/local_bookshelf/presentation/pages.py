from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Form, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse

from local_bookshelf.business.search_service import SearchService
from local_bookshelf.domain.exceptions import BookError
from local_bookshelf.domain.models import SearchMode
from local_bookshelf.presentation.dependencies import (
    BookServiceDependency,
    SearchServiceDependency,
)
from local_bookshelf.presentation.handlers import (
    error_status,
    register_book,
    templates,
)

page_router = APIRouter(
    include_in_schema=False, default_response_class=HTMLResponse
)


def _render_home(
    request: Request,
    service: SearchService,
    query: str = "",
    search_mode: SearchMode = "keyword",
    *,
    isbn_input: str = "",
    error: str = "",
    status_code: int = HTTPStatus.OK,
) -> HTMLResponse:
    search_error = ""
    try:
        books = service.search(query, search_mode)
    except BookError as failure:
        books = []
        search_error = str(failure)
        status_code = error_status(failure)

    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "books": books,
            "query": query,
            "search_mode": search_mode,
            "search_error": search_error,
            "isbn_input": isbn_input,
            "error": error,
        },
        status_code=status_code,
    )


@page_router.get("/")
def home(
    request: Request,
    service: SearchServiceDependency,
    query: str = "",
    search_mode: SearchMode = "keyword",
) -> HTMLResponse:
    return _render_home(request, service, query, search_mode)


@page_router.post("/books")
def register_page(
    tasks: BackgroundTasks,
    search: SearchServiceDependency,
    request: Request,
    service: BookServiceDependency,
    isbn: Annotated[str, Form()],
) -> Response:
    try:
        book = register_book(isbn, service, search, tasks)
    except BookError as failure:
        return _render_home(
            request,
            search,
            isbn_input=isbn,
            error=str(failure),
            status_code=error_status(failure),
        )

    return RedirectResponse(
        request.url_for("book_page", isbn=book.isbn),
        status_code=HTTPStatus.SEE_OTHER,
    )


@page_router.get("/books/{isbn}")
def book_page(
    request: Request, isbn: str, service: BookServiceDependency
) -> HTMLResponse:
    book = service.get(isbn)

    return templates.TemplateResponse(request, "book.html", {"book": book})


@page_router.post("/books/{isbn}/delete")
def delete_page(
    request: Request, isbn: str, service: BookServiceDependency
) -> RedirectResponse:
    service.remove(isbn)

    return RedirectResponse(
        request.url_for("home"), status_code=HTTPStatus.SEE_OTHER
    )
