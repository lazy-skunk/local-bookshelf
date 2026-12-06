from pydantic import BaseModel


class RegistrationRequest(BaseModel):
    isbn: str


class RegistrationResponse(BaseModel):
    isbn: str


class BookSummary(BaseModel):
    isbn: str
    title: str
    year: int
    similarity: float | None


class BookDetail(BaseModel):
    isbn: str
    title: str
    author: str
    publisher: str
    publicationDate: str
    subjects: str
    description: str
    tableOfContents: str
    url: str
    sourceXml: str
    metadataText: str
