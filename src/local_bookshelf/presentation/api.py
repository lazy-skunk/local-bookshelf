from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Body, Depends, Response
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from local_bookshelf.domain import models
from local_bookshelf.domain.models import Book, SearchMode
from local_bookshelf.presentation.dependencies import (
    BookServiceDependency,
    SearchServiceDependency,
)
from local_bookshelf.presentation.handlers import register_book
from local_bookshelf.presentation.security import require_bearer_token


class ErrorResponse(BaseModel):
    detail: str


class RegistrationRequest(BaseModel):
    isbn: str


class RegistrationResponse(BaseModel):
    isbn: str


class BookSummary(BaseModel):
    isbn: str
    title: str
    year: int
    similarity: float | None


class BookDetail(BaseModel):
    model_config = ConfigDict(
        from_attributes=True, alias_generator=to_camel, validate_by_name=True
    )
    isbn: str
    title: str
    author: str
    publisher: str
    publication_date: str
    subjects: str
    description: str
    table_of_contents: str
    url: str
    source_xml: str
    metadata_text: str


api_router = APIRouter(
    prefix="/api/books",
    dependencies=[Depends(require_bearer_token)],
    responses={
        HTTPStatus.UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Bearer トークンが無効または未指定",
        }
    },
)


@api_router.get(
    "",
    response_model=list[BookSummary],
    responses={
        HTTPStatus.SERVICE_UNAVAILABLE: {
            "model": ErrorResponse,
            "description": "意味検索失敗",
        }
    },
)
def index(
    service: SearchServiceDependency,
    query: str = "",
    search_mode: SearchMode = "keyword",
) -> list[models.BookSummary]:
    return service.search(query, search_mode)


@api_router.post(
    "",
    status_code=HTTPStatus.CREATED,
    responses={
        HTTPStatus.BAD_REQUEST: {
            "model": ErrorResponse,
            "description": "ISBNが不正",
        },
        HTTPStatus.NOT_FOUND: {
            "model": ErrorResponse,
            "description": "書誌情報なし",
        },
        HTTPStatus.CONFLICT: {
            "model": ErrorResponse,
            "description": "登録済み",
        },
        HTTPStatus.SERVICE_UNAVAILABLE: {
            "model": ErrorResponse,
            "description": "書誌情報サービスの一時的な停止",
        },
        HTTPStatus.GATEWAY_TIMEOUT: {
            "model": ErrorResponse,
            "description": "書誌情報の取得タイムアウト",
        },
        HTTPStatus.BAD_GATEWAY: {
            "model": ErrorResponse,
            "description": "書誌情報の取得失敗",
        },
        HTTPStatus.CREATED: {
            "content": {
                "application/json": {"example": {"isbn": "9780132350884"}}
            }
        },
    },
)
def register_isbn(
    tasks: BackgroundTasks,
    search: SearchServiceDependency,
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
    service: BookServiceDependency,
) -> RegistrationResponse:
    book = register_book(body.isbn, service, search, tasks)
    return RegistrationResponse(isbn=book.isbn)


@api_router.get(
    "/{isbn}",
    response_model=BookDetail,
    responses={
        HTTPStatus.NOT_FOUND: {
            "model": ErrorResponse,
            "description": "書籍が存在しない",
        }
    },
)
def detail(isbn: str, service: BookServiceDependency) -> Book:
    return service.get(isbn)


@api_router.delete("/{isbn}", status_code=HTTPStatus.NO_CONTENT)
def remove(isbn: str, service: BookServiceDependency) -> Response:
    service.remove(isbn)

    return Response(status_code=HTTPStatus.NO_CONTENT)
