from typing import Annotated

from fastapi import Depends, Request

from local_bookshelf.books.database import Database
from local_bookshelf.books.search import Embedder


def get_database(request: Request) -> Database:
    return request.app.state.database


def get_embedder(request: Request) -> Embedder:
    return request.app.state.embedder


DatabaseDependency = Annotated[Database, Depends(get_database)]
EmbedderDependency = Annotated[Embedder, Depends(get_embedder)]
