from pathlib import Path

import pytest
from pytest_mock import MockerFixture

from local_bookshelf.infrastructure.embedder import Embedder, EmbeddingError


def test_model_download_timeout_cleans_temporary_file(
    tmp_path: Path, mocker: MockerFixture
) -> None:
    mocker.patch(
        "local_bookshelf.infrastructure.embedder.urlopen",
        side_effect=TimeoutError,
    )
    with pytest.raises(EmbeddingError):
        Embedder(tmp_path).embed("検索クエリ: test")
    assert not any(path.is_file() for path in tmp_path.rglob("*"))
