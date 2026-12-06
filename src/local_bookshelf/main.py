import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from local_bookshelf.books.database import Database
from local_bookshelf.books.http_errors import handle_book_error
from local_bookshelf.books.routes import api_router, page_router
from local_bookshelf.books.search import Embedder
from local_bookshelf.books.service import BookError
from local_bookshelf.middleware import check_origin


def _configure_logging() -> None:
    logger = logging.getLogger("local_bookshelf")
    logger.setLevel(logging.INFO)
    if not logger.hasHandlers():
        logger.addHandler(logging.StreamHandler())


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncGenerator[None]:
    _configure_logging()

    database = Database()
    database.initialize()
    app.state.database = database
    app.state.embedder = Embedder()

    yield


def create_app() -> FastAPI:
    app = FastAPI(lifespan=_lifespan)

    app.add_exception_handler(BookError, handle_book_error)

    app.include_router(api_router)
    app.include_router(page_router)

    app.mount(
        "/static",
        StaticFiles(directory=Path(__file__).parent / "static"),
        name="static",
    )

    app.add_middleware(BaseHTTPMiddleware, dispatch=check_origin)
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"]
    )

    return app
