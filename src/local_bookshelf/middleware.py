from http import HTTPStatus

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import RequestResponseEndpoint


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
