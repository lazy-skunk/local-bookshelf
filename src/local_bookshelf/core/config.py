from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings

_DATA = Path(__file__).resolve().parents[3] / "data"


class Settings(BaseSettings):
    books_api_token: SecretStr | None = None
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = (
        "INFO"
    )
    postgres_host: str
    postgres_db: str
    postgres_user: str
    postgres_password: SecretStr
    model_directory: Path = _DATA / "models"
    allowed_hosts: list[str] = ["127.0.0.1", "localhost"]
