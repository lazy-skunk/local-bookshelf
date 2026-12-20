from http import HTTPStatus
from secrets import compare_digest
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.middleware.base import RequestResponseEndpoint

from local_bookshelf.core.config import Settings

_bearer = HTTPBearer(auto_error=False)


def require_bearer_token(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(_bearer)
    ],
) -> None:
    settings: Settings = request.app.state.settings
    token = settings.books_api_token
    expected = token.get_secret_value() if token else None

    if (
        not expected
        or credentials is None
        or not compare_digest(
            credentials.credentials.encode(), expected.encode()
        )
    ):
        raise HTTPException(
            status_code=HTTPStatus.UNAUTHORIZED,
            detail="有効な Bearer トークンが必要です。",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def check_origin(
    request: Request, call_next: RequestResponseEndpoint
) -> Response:
    if request.method in {"POST", "DELETE"}:
        origin = request.headers.get("Origin")
        expected_origin = f"{request.url.scheme}://{request.headers['host']}"
        is_cross_site = request.headers.get("Sec-Fetch-Site") == "cross-site"
        has_different_origin = bool(origin) and origin != expected_origin
        if is_cross_site or has_different_origin:
            return JSONResponse(
                {"detail": "アクセスが拒否されました。"}, HTTPStatus.FORBIDDEN
            )

    return await call_next(request)
