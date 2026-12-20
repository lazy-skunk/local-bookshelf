import hashlib
import logging
from collections.abc import Sequence
from operator import attrgetter
from unicodedata import normalize

import numpy as np

from local_bookshelf.domain.exceptions import (
    BookSearchError,
)
from local_bookshelf.domain.models import Book, BookSummary, SearchMode
from local_bookshelf.infrastructure.embedder import (
    CACHE_PREFIX,
    Embedder,
    EmbeddingError,
)
from local_bookshelf.infrastructure.repository import (
    BookRepository,
    EmbeddingCacheError,
    EmbeddingRepository,
)

_logger = logging.getLogger(__name__)


_MIN_COSINE_SIMILARITY = -1.0


class SearchService:
    def __init__(
        self,
        repository: BookRepository,
        embedder: Embedder,
        cache: EmbeddingRepository,
    ) -> None:
        self._repository = repository
        self._embedder = embedder
        self._cache = cache

    def search(
        self,
        query: str = "",
        search_mode: SearchMode = "keyword",
    ) -> list[BookSummary]:
        query = query.strip()
        mode = search_mode if query else "list"
        _logger.info(f"Book search started (mode={mode})")
        books = sorted(
            self._repository.books(),
            key=attrgetter("publication_order"),
            reverse=True,
        )
        ranked: Sequence[tuple[Book, float | None]]
        if query and search_mode == "semantic":
            try:
                ranked = _rank_books(query, books, self._cache, self._embedder)
            except EmbeddingCacheError as error:
                _logger.exception("Embedding cache unavailable")
                raise BookSearchError(
                    "意味検索用データにアクセスできませんでした。"
                ) from error
            except EmbeddingError as error:
                _logger.exception("Semantic search failed")
                raise BookSearchError(
                    "意味検索に失敗しました。"
                    "モデルの取得や実行環境を確認してください。",
                ) from error
        else:
            if query:
                books = _keyword_books(query, books)
            ranked = [(book, None) for book in books]

        summaries = []
        for book, similarity in ranked:
            summaries.append(
                BookSummary(
                    isbn=book.isbn,
                    title=book.title,
                    year=book.publication_order[0],
                    similarity=similarity,
                )
            )
        _logger.info(
            f"Book search completed (mode={mode}, results={len(summaries)})"
        )
        return summaries

    def prepare_embeddings(self, book: Book) -> None:
        try:
            _logger.info("Preparing book embeddings")
            vectors = _book_vectors(book, self._cache, self._embedder)
            _logger.info(f"Book embeddings ready (chunks={len(vectors)})")
        except EmbeddingError, EmbeddingCacheError:
            _logger.exception("Embedding deferred until next search")


def _keyword_books(query: str, books: list[Book]) -> list[Book]:
    terms = normalize("NFKC", query).casefold().split()

    matches = []
    for book in books:
        book_text = f"{book.isbn}\n{book.title}\n{book.metadata_text}"
        book_text = normalize("NFKC", book_text).casefold()
        if all(term in book_text for term in terms):
            matches.append(book)

    return matches


def _book_vectors(
    book: Book, cache: EmbeddingRepository, embedder: Embedder
) -> list[list[float]]:
    vectors = []
    generated = 0
    for text in embedder.chunks(f"{book.title}\n{book.metadata_text}"):
        document = f"検索文書: {text}"
        key = hashlib.sha256(
            f"{CACHE_PREFIX}\n{document}".encode()
        ).hexdigest()
        vector = cache.embedding(key)
        if vector is None:
            vector = embedder.embed(document)
            cache.save_embedding(key, vector)
            generated += 1
        vectors.append(vector)
    _logger.debug(
        f"Book embeddings (cached={len(vectors) - generated}, "
        f"generated={generated})"
    )
    return vectors


def _rank_books(
    query: str,
    books: list[Book],
    cache: EmbeddingRepository,
    embedder: Embedder,
) -> list[tuple[Book, float]]:
    if not books:
        return []

    query_vector = embedder.embed(f"検索クエリ: {query}")
    results = []
    for book in books:
        score = _MIN_COSINE_SIMILARITY
        for vector in _book_vectors(book, cache, embedder):
            score = max(score, float(np.dot(query_vector, vector)))
        results.append((book, score))
    return sorted(results, key=lambda result: result[1], reverse=True)
