import logging

import psycopg
from psycopg.rows import DictRow, dict_row

from local_bookshelf.core.config import Settings

_logger = logging.getLogger(__name__)


class Database:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def initialize(self) -> None:
        _logger.info("Initializing PostgreSQL")
        with self.connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS books (
                    isbn TEXT PRIMARY KEY,
                    source_xml TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS embeddings (
                    key TEXT PRIMARY KEY,
                    vector DOUBLE PRECISION[] NOT NULL
                )
                """
            )
        _logger.info("DB ready")

    def connect(self) -> psycopg.Connection[DictRow]:
        return psycopg.Connection[DictRow].connect(
            host=self._settings.postgres_host,
            dbname=self._settings.postgres_db,
            user=self._settings.postgres_user,
            password=self._settings.postgres_password.get_secret_value(),
            row_factory=dict_row,
        )
