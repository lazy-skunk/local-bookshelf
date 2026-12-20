import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from local_bookshelf.core.config import Settings
from local_bookshelf.core.logging import configure_logging
from local_bookshelf.domain.exceptions import BookError
from local_bookshelf.infrastructure.database import Database
from local_bookshelf.infrastructure.embedder import Embedder
from local_bookshelf.infrastructure.ndl.client import NdlClient
from local_bookshelf.presentation.api import api_router
from local_bookshelf.presentation.handlers import (
    handle_book_error,
    handle_validation_error,
)
from local_bookshelf.presentation.pages import page_router
from local_bookshelf.presentation.security import check_origin

_logger = logging.getLogger(__name__)

_NDL_CONNECT_TIMEOUT_SECONDS = 5
_NDL_TIMEOUT_SECONDS = 15
_NDL_MAX_ATTEMPTS = 3
_NDL_RETRY_DELAY_SECONDS = 5


def create_app() -> FastAPI:
    settings = Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        configure_logging(settings.log_level)
        _logger.info("Starting bookshelf")

        database = Database(settings)
        database.initialize()
        app.state.settings = settings
        app.state.database = database
        app.state.embedder = Embedder(settings.model_directory)

        timeout = httpx.Timeout(
            _NDL_TIMEOUT_SECONDS,
            connect=_NDL_CONNECT_TIMEOUT_SECONDS,
        )
        with httpx.Client(timeout=timeout) as client:
            app.state.ndl_client = NdlClient(
                client,
                max_attempts=_NDL_MAX_ATTEMPTS,
                retry_delay=_NDL_RETRY_DELAY_SECONDS,
            )
            _logger.info("Bookshelf ready")
            yield
        _logger.info("Bookshelf stopped")

    app = FastAPI(lifespan=lifespan)

    app.add_exception_handler(RequestValidationError, handle_validation_error)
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
        TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts
    )

    return app
