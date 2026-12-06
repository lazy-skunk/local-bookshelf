import os
from http import HTTPStatus
from secrets import compare_digest
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

_bearer = HTTPBearer(auto_error=False)


def require_bearer_token(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(_bearer)
    ],
) -> None:
    expected = os.getenv("BOOKS_API_TOKEN")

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
