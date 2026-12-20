import pytest
from fastapi.testclient import TestClient

from local_bookshelf.main import create_app


@pytest.mark.parametrize(
    ("method", "path", "authorization"),
    [
        ("GET", "/api/books", None),
        ("POST", "/api/books", "Bearer wrong-token"),
        ("GET", "/api/books/9784000103435", "Basic test-token"),
        ("DELETE", "/api/books/9784000103435", None),
    ],
)
def test_api_rejects_invalid_authorization(
    client: TestClient, method: str, path: str, authorization: str | None
) -> None:
    del client.headers["Authorization"]
    headers = {} if authorization is None else {"Authorization": authorization}

    response = client.request(
        method,
        path,
        headers=headers,
        json={"isbn": "9784000103435"} if method == "POST" else None,
    )

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_api_requires_configured_token(
    mock_database: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("BOOKS_API_TOKEN", raising=False)
    app = create_app()
    with TestClient(app, base_url="http://localhost") as client:
        response = client.get(
            "/api/books", headers={"Authorization": "Bearer test-token"}
        )

    assert response.status_code == 401
