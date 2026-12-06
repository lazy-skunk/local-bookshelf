from collections.abc import Callable, Iterator
from contextlib import closing

import pytest
from fastapi.testclient import TestClient
from pytest_mock import MockerFixture

from local_bookshelf.books.database import Database
from local_bookshelf.books.dependencies import get_database, get_embedder
from local_bookshelf.books.search import Embedder
from local_bookshelf.main import create_app


@pytest.fixture
def client(
    database: Database, mocker: MockerFixture, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    monkeypatch.setenv("BOOKS_API_TOKEN", "test-token")
    database.initialize()
    embedder = mocker.create_autospec(Embedder, instance=True)
    embedder.chunks.side_effect = lambda text: iter((text,))
    embedder.embed.return_value = [1.0, 0.0]

    app = create_app()
    app.dependency_overrides[get_database] = lambda: database
    app.dependency_overrides[get_embedder] = lambda: embedder

    with closing(TestClient(app, base_url="http://localhost")) as client:
        client.headers["Authorization"] = "Bearer test-token"
        yield client


@pytest.fixture
def book(
    bibliographic_record: Callable[..., dict[str, str]], mocker: MockerFixture
) -> dict[str, str]:
    record = bibliographic_record()
    mocker.patch(
        "local_bookshelf.books.service.lookup_isbn", return_value=record
    )
    return record


@pytest.fixture
def registered_book(
    database: Database, book: dict[str, str]
) -> dict[str, str]:
    database.save(book["isbn"], book["sourceXml"])
    return book


@pytest.mark.parametrize(
    "authorization", [None, "Bearer wrong-token", "Basic test-token"]
)
def test_api_rejects_invalid_authorization(
    client: TestClient, authorization: str | None
) -> None:
    del client.headers["Authorization"]
    headers = {} if authorization is None else {"Authorization": authorization}

    response = client.get("/api/books", headers=headers)

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_api_requires_configured_token(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("BOOKS_API_TOKEN")

    response = client.get("/api/books")

    assert response.status_code == 401


@pytest.mark.parametrize("path", ["/", "/docs", "/static/script.js"])
def test_browser_resources_are_public(client: TestClient, path: str) -> None:
    del client.headers["Authorization"]

    response = client.get(path)

    assert response.status_code == 200


def test_openapi_advertises_bearer_authentication(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()
    assert schema["components"]["securitySchemes"]["HTTPBearer"] == {
        "type": "http",
        "scheme": "bearer",
    }

    paths = schema["paths"]
    for path, method in (
        ("/api/books", "get"),
        ("/api/books", "post"),
        ("/api/books/{isbn}", "get"),
        ("/api/books/{isbn}", "delete"),
    ):
        assert paths[path][method]["security"] == [{"HTTPBearer": []}]


def test_openapi_documents_registration_request_and_response(
    client: TestClient,
) -> None:
    schema = client.get("/openapi.json").json()
    registration = schema["paths"]["/api/books"]["post"]
    request = registration["requestBody"]["content"]["application/json"]
    response = registration["responses"]["201"]["content"]["application/json"]

    assert (
        request["schema"]["$ref"] == "#/components/schemas/RegistrationRequest"
    )
    assert (
        response["schema"]["$ref"]
        == "#/components/schemas/RegistrationResponse"
    )
    assert request["examples"]["isbn13"]["value"] == {"isbn": "9780132350884"}
    assert response["example"] == {"isbn": "9780132350884"}


def test_api_creates_book(client: TestClient, book: dict[str, str]) -> None:
    response = client.post("/api/books", json={"isbn": book["isbn"]})

    assert response.status_code == 201
    assert response.json() == {"isbn": book["isbn"]}


def test_api_rejects_duplicate_book_without_ndl_lookup(
    client: TestClient,
    registered_book: dict[str, str],
    mocker: MockerFixture,
) -> None:
    lookup = mocker.patch("local_bookshelf.books.service.lookup_isbn")

    response = client.post(
        "/api/books", json={"isbn": registered_book["isbn"]}
    )

    assert response.status_code == 409
    lookup.assert_not_called()


def test_api_returns_book_detail(
    client: TestClient, registered_book: dict[str, str]
) -> None:
    response = client.get(f"/api/books/{registered_book['isbn']}")

    assert response.json() == registered_book


@pytest.mark.parametrize(
    ("mode", "similarity"), [("keyword", None), ("semantic", 1.0)]
)
def test_api_searches_books(
    client: TestClient,
    registered_book: dict[str, str],
    mode: str,
    similarity: float | None,
) -> None:
    isbn = registered_book["isbn"]
    summary = {
        "isbn": isbn,
        "title": registered_book["title"],
        "year": 2026,
        "similarity": similarity,
    }

    response = client.get(
        "/api/books", params={"query": isbn, "search_mode": mode}
    )

    assert response.json() == [summary]


def test_cross_origin_delete_preserves_book(
    client: TestClient, registered_book: dict[str, str]
) -> None:
    path = f"/api/books/{registered_book['isbn']}"

    response = client.delete(path, headers={"Origin": "http://other.test"})

    assert response.status_code == 403
    assert client.get(path).status_code == 200


def test_api_deletes_book_without_response_body(
    client: TestClient, registered_book: dict[str, str]
) -> None:
    path = f"/api/books/{registered_book['isbn']}"

    response = client.delete(path, headers={"Origin": "http://localhost"})

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(path).status_code == 404


def test_api_rejects_invalid_isbn(client: TestClient) -> None:
    response = client.post("/api/books", json={"isbn": "invalid"})

    assert response.status_code == 400


def test_bookshelf_rejects_invalid_isbn(client: TestClient) -> None:
    response = client.post("/books", data={"isbn": "invalid"})

    assert response.status_code == 400
    assert 'role="alert"' in response.text


def test_bookshelf_renders_search_results_container(
    client: TestClient,
) -> None:
    response = client.get("/")

    assert 'id="search-results"' in response.text


def test_bookshelf_registration_redirects_to_book(
    client: TestClient, book: dict[str, str]
) -> None:
    created = client.post(
        "/books", data={"isbn": book["isbn"]}, follow_redirects=False
    )

    assert created.status_code == 303
    response = client.get(created.headers["location"])
    assert response.status_code == 200
    assert book["title"] in response.text


def test_bookshelf_renders_semantic_search(
    client: TestClient, registered_book: dict[str, str]
) -> None:
    response = client.get(
        "/",
        params={"query": registered_book["isbn"], "search_mode": "semantic"},
    )

    assert response.status_code == 200
    assert "1.000" in response.text


def test_bookshelf_delete_redirects_to_home(
    client: TestClient, registered_book: dict[str, str]
) -> None:
    isbn = registered_book["isbn"]
    response = client.post(
        f"/books/{isbn}/delete",
        headers={"Origin": "http://localhost"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "http://localhost/"
    assert client.get(f"/books/{isbn}").status_code == 404
