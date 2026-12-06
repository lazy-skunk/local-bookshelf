from http import HTTPStatus
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Form, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from local_bookshelf.books import service
from local_bookshelf.books.auth import require_bearer_token
from local_bookshelf.books.database import Database
from local_bookshelf.books.dependencies import (
    DatabaseDependency,
    EmbedderDependency,
)
from local_bookshelf.books.http_errors import BOOK_ERROR_STATUS
from local_bookshelf.books.schemas import (
    BookDetail,
    BookSummary,
    RegistrationRequest,
    RegistrationResponse,
)
from local_bookshelf.books.search import Embedder

api_router = APIRouter(
    prefix="/api/books",
    dependencies=[Depends(require_bearer_token)],
    responses={
        HTTPStatus.UNAUTHORIZED: {
            "description": "Bearer トークンが無効または未指定"
        }
    },
)


@api_router.get("")
def index(
    database: DatabaseDependency,
    embedder: EmbedderDependency,
    query: str = "",
    search_mode: service.SearchMode = "keyword",
) -> list[BookSummary]:
    return [
        BookSummary.model_validate(book)
        for book in service.search_books(
            database, embedder, query, search_mode
        )
    ]


@api_router.post(
    "",
    status_code=HTTPStatus.CREATED,
    responses={
        HTTPStatus.CREATED: {
            "content": {
                "application/json": {"example": {"isbn": "9780132350884"}}
            }
        }
    },
)
def register_isbn(
    body: Annotated[
        RegistrationRequest,
        Body(
            openapi_examples={
                "isbn13": {
                    "summary": "ISBN-13 で書籍を登録",
                    "value": {"isbn": "9780132350884"},
                }
            }
        ),
    ],
    database: DatabaseDependency,
) -> RegistrationResponse:
    return RegistrationResponse(
        isbn=service.register_book(body.isbn, database)
    )


@api_router.get("/{isbn}")
def detail(isbn: str, database: DatabaseDependency) -> BookDetail:
    return BookDetail.model_validate(service.get_book(isbn, database))


@api_router.delete("/{isbn}", status_code=HTTPStatus.NO_CONTENT)
def remove(isbn: str, database: DatabaseDependency) -> Response:
    service.remove_book(isbn, database)

    return Response(status_code=HTTPStatus.NO_CONTENT)


page_router = APIRouter(include_in_schema=False)
_books_dir = Path(__file__).resolve().parent
_templates = Jinja2Templates(
    directory=[_books_dir / "templates", _books_dir.parent / "templates"]
)


def _render_home(
    request: Request,
    database: Database,
    embedder: Embedder,
    query: str = "",
    search_mode: service.SearchMode = "keyword",
    *,
    isbn_input: str = "",
    error: str = "",
    status_code: int = HTTPStatus.OK,
) -> HTMLResponse:
    search_error = ""
    try:
        books = service.search_books(database, embedder, query, search_mode)
    except service.BookError as failure:
        books = []
        search_error = str(failure)
        status_code = BOOK_ERROR_STATUS[failure.reason]

    return _templates.TemplateResponse(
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


@page_router.get("/", response_class=HTMLResponse)
def home(
    request: Request,
    database: DatabaseDependency,
    embedder: EmbedderDependency,
    query: str = "",
    search_mode: service.SearchMode = "keyword",
) -> HTMLResponse:
    return _render_home(request, database, embedder, query, search_mode)


@page_router.post("/books", response_class=HTMLResponse)
def register_page(
    request: Request,
    database: DatabaseDependency,
    embedder: EmbedderDependency,
    isbn: Annotated[str, Form()],
) -> Response:
    try:
        registered_isbn = service.register_book(isbn, database)
    except service.BookError as failure:
        return _render_home(
            request,
            database,
            embedder,
            isbn_input=isbn,
            error=str(failure),
            status_code=BOOK_ERROR_STATUS[failure.reason],
        )

    return RedirectResponse(
        request.url_for("book_page", isbn=registered_isbn),
        status_code=HTTPStatus.SEE_OTHER,
    )


@page_router.get("/books/{isbn}", response_class=HTMLResponse)
def book_page(
    request: Request, isbn: str, database: DatabaseDependency
) -> HTMLResponse:
    book = service.get_book(isbn, database)

    return _templates.TemplateResponse(request, "book.html", {"book": book})


@page_router.post("/books/{isbn}/delete")
def delete_page(
    request: Request, isbn: str, database: DatabaseDependency
) -> RedirectResponse:
    service.remove_book(isbn, database)

    return RedirectResponse(
        request.url_for("home"), status_code=HTTPStatus.SEE_OTHER
    )
