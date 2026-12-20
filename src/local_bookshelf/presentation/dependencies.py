from typing import Annotated

from fastapi import Depends, Request

from local_bookshelf.business.book_service import BookService
from local_bookshelf.business.search_service import SearchService
from local_bookshelf.infrastructure.database import Database
from local_bookshelf.infrastructure.embedder import Embedder
from local_bookshelf.infrastructure.ndl.client import NdlClient
from local_bookshelf.infrastructure.repository import (
    BookRepository,
    EmbeddingRepository,
)


def _get_database(request: Request) -> Database:
    return request.app.state.database


def _get_embedder(request: Request) -> Embedder:
    return request.app.state.embedder


def _get_ndl_client(request: Request) -> NdlClient:
    return request.app.state.ndl_client


def _get_book_service(
    database: Annotated[Database, Depends(_get_database)],
    client: Annotated[NdlClient, Depends(_get_ndl_client)],
) -> BookService:
    return BookService(BookRepository(database), client)


def _get_search_service(
    database: Annotated[Database, Depends(_get_database)],
    embedder: Annotated[Embedder, Depends(_get_embedder)],
) -> SearchService:
    return SearchService(
        repository=BookRepository(database),
        embedder=embedder,
        cache=EmbeddingRepository(database),
    )


BookServiceDependency = Annotated[BookService, Depends(_get_book_service)]
SearchServiceDependency = Annotated[
    SearchService, Depends(_get_search_service)
]
