import re
from dataclasses import dataclass, field
from typing import Literal
from unicodedata import normalize

SearchMode = Literal["keyword", "semantic"]


def _publication_order(value: str) -> tuple[int, int]:
    publication_date = normalize("NFKC", value).strip()
    date_match = re.match(
        r"^(?P<year>[0-9]{4})(?![0-9])"
        r"(?:\s*[.年/-]\s*(?P<month>[0-9]{1,2}))?",
        publication_date,
    )

    if date_match is None:
        return (0, 0)

    year = int(date_match["year"])
    month = int(date_match["month"] or 0)

    return (year, month if 1 <= month <= 12 else 0)


@dataclass(frozen=True, slots=True)
class Book:
    isbn: str
    title: str
    author: str
    publisher: str
    publication_date: str
    subjects: str
    description: str
    table_of_contents: str
    url: str
    source_xml: str
    metadata_text: str
    publication_order: tuple[int, int] = field(init=False, repr=False)

    def matches(self, terms: list[str]) -> bool:
        text = f"{self.isbn}\n{self.title}\n{self.metadata_text}"
        normalized = normalize("NFKC", text).casefold()
        return all(term in normalized for term in terms)

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "publication_order",
            _publication_order(self.publication_date),
        )


@dataclass(frozen=True, slots=True)
class BookSummary:
    isbn: str
    title: str
    year: int
    similarity: float | None
