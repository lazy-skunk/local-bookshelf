import logging
from http import HTTPStatus
from time import sleep
from xml.etree.ElementTree import ParseError

import httpx
from defusedxml.common import DefusedXmlException

from local_bookshelf.domain.models import Book
from local_bookshelf.infrastructure.ndl.parser import (
    InvalidRecordError,
    parse_isbn_response,
)

_logger = logging.getLogger(__name__)


class NdlLookupError(Exception):
    pass


class NdlTimeoutError(NdlLookupError):
    pass


class NdlUnavailableError(NdlLookupError):
    pass


class NdlClient:
    def __init__(
        self, client: httpx.Client, *, max_attempts: int, retry_delay: float
    ) -> None:
        self._client = client
        self._max_attempts = max_attempts
        self._retry_delay = retry_delay

    def lookup(self, isbn: str) -> Book | None:
        attempt = 1
        while True:
            try:
                response = self._fetch(isbn)
                break
            except (NdlTimeoutError, NdlUnavailableError) as error:
                if attempt >= self._max_attempts:
                    raise
                _logger.warning(
                    "NDL lookup failed "
                    f"(attempt={attempt}/{self._max_attempts}, "
                    f"error={type(error).__name__}). "
                    f"Retrying in {self._retry_delay} seconds"
                )
                attempt += 1
                sleep(self._retry_delay)

        try:
            return parse_isbn_response(
                response.content.decode("utf-8-sig"), isbn
            )
        except (
            UnicodeDecodeError,
            ParseError,
            DefusedXmlException,
            InvalidRecordError,
        ) as error:
            raise NdlLookupError from error

    def _fetch(self, isbn: str) -> httpx.Response:
        params = {
            "operation": "searchRetrieve",
            "query": f'isbn="{isbn}" AND dpid=iss-ndl-opac',
            "recordSchema": "dcndl",
            "recordPacking": "xml",
            "maximumRecords": "1",
        }
        try:
            response = self._client.get(
                "https://ndlsearch.ndl.go.jp/api/sru", params=params
            )
            return response.raise_for_status()
        except httpx.TimeoutException as error:
            raise NdlTimeoutError from error
        except (httpx.NetworkError, httpx.RemoteProtocolError) as error:
            raise NdlUnavailableError from error
        except httpx.HTTPStatusError as error:
            match error.response.status_code:
                case HTTPStatus.GATEWAY_TIMEOUT:
                    raise NdlTimeoutError from error
                case HTTPStatus.BAD_GATEWAY | HTTPStatus.SERVICE_UNAVAILABLE:
                    raise NdlUnavailableError from error
                case _:
                    raise NdlLookupError from error
        except httpx.RequestError as error:
            raise NdlLookupError from error
