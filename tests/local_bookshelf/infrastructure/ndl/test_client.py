from collections.abc import Callable
from unittest.mock import MagicMock

import httpx
import pytest
from fastapi.testclient import TestClient
from pytest_mock import MockerFixture

from local_bookshelf.domain.models import Book

_PAYLOAD = {"isbn": "9784000103435"}


@pytest.fixture
def transport(mocker: MockerFixture) -> MagicMock:
    mocker.patch("local_bookshelf.infrastructure.ndl.client.sleep")
    return mocker.patch("httpx.HTTPTransport.handle_request")


@pytest.mark.parametrize(
    ("failure", "status", "attempts"),
    [
        (httpx.ReadTimeout("slow"), 504, 3),
        (httpx.ConnectError("offline"), 503, 3),
        (httpx.Response(503), 503, 3),
        (httpx.Response(404), 502, 1),
        (httpx.Response(200, text="<broken"), 502, 1),
        (
            httpx.Response(
                200, text="<r><numberOfRecords>0</numberOfRecords></r>"
            ),
            404,
            1,
        ),
    ],
)
def test_lookup_failure(
    client: TestClient,
    transport: MagicMock,
    failure: httpx.Response | Exception,
    status: int,
    attempts: int,
) -> None:
    transport.side_effect = [failure] * attempts
    response = client.post("/api/books", json=_PAYLOAD)
    assert response.status_code == status
    expected = {
        404: "見つかりません",
        502: "書誌情報",
        503: "利用できません",
        504: "タイムアウト",
    }
    assert expected[status] in response.json()["detail"]
    assert transport.call_count == attempts
    assert client.get("/api/books").json() == []


def test_retry_succeeds(
    client: TestClient,
    transport: MagicMock,
    bibliographic_record: Callable[..., Book],
) -> None:
    transport.side_effect = [
        httpx.Response(503),
        httpx.Response(200, text=bibliographic_record().source_xml),
    ]
    assert client.post("/api/books", json=_PAYLOAD).status_code == 201
    assert transport.call_count == 2
    assert len(client.get("/api/books").json()) == 1
