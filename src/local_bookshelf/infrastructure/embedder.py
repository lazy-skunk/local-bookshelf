import hashlib
import logging
import os
from collections.abc import Iterator
from http.client import HTTPException
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from urllib.request import urlopen

from tokenizers import Tokenizer
from transformers import ModernBertModel

_logger = logging.getLogger(__name__)

_MODEL = "cl-nagoya/ruri-v3-310m"
_REVISION = "18b60fb8c2b9df296fb4212bb7d23ef94e579cd3"
CACHE_PREFIX = f"{_MODEL}@{_REVISION}:fp32:mean:retrieval:v1"

_MODEL_DOWNLOAD_TIMEOUT_SECONDS = 60
_CHUNK_SIZE_TOKENS = 384
_CHUNK_OVERLAP_TOKENS = 64
_MODEL_MAX_INPUT_TOKENS = 8192
_EMBEDDING_DIMENSIONS = 768
_CHECKSUMS = {
    "config.json": (
        "0f4eee1ac5634e11b095441246c59adc54818872e18478622338c61bc67847f8"
    ),
    "tokenizer.json": (
        "0a94ac9a0a02c067bdef25b72ae9f4ee33f48f552e55988d444f6d25eeb1d062"
    ),
    "model.safetensors": (
        "8229a6c3bbb16aa1a563eb62df60855af75b5e6e9c586f2ae571d3ab30df2804"
    ),
}


class EmbeddingError(Exception):
    pass


def _model_file(directory: Path, name: str) -> Path:
    try:
        return _download_if_missing(directory, name)
    except (OSError, HTTPException) as error:
        raise EmbeddingError(f"Cannot load {name}") from error


def _download_if_missing(directory: Path, name: str) -> Path:
    path = directory / name

    if path.is_file():
        return path

    _logger.info(f"Downloading: {name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://huggingface.co/{_MODEL}/resolve/{_REVISION}/{name}"

    with NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        temporary_path = Path(temporary.name)
        try:
            with urlopen(
                url, timeout=_MODEL_DOWNLOAD_TIMEOUT_SECONDS
            ) as response:
                digest = hashlib.sha256()
                while block := response.read(1024 * 1024):
                    digest.update(block)
                    temporary.write(block)
                if digest.hexdigest() != _CHECKSUMS[name]:
                    raise EmbeddingError(f"Invalid download: {name}")
            temporary.close()
            os.replace(temporary_path, path)
        finally:
            temporary.close()
            temporary_path.unlink(missing_ok=True)

    _logger.info(f"Downloaded: {name}")
    return path


class Embedder:
    def __init__(self, directory: Path) -> None:
        self._directory = directory / _REVISION
        self._lock = Lock()
        self._model: ModernBertModel | None = None
        self._tokenizer: Tokenizer

    def _load(self) -> ModernBertModel:
        with self._lock:
            if self._model is None:
                _logger.info(f"Loading model {_MODEL} (revision={_REVISION})")
                for name in _CHECKSUMS:
                    _model_file(self._directory, name)
                try:
                    self._tokenizer = Tokenizer.from_file(
                        str(self._directory / "tokenizer.json")
                    )
                    model = ModernBertModel.from_pretrained(
                        self._directory,
                        local_files_only=True,
                        use_safetensors=True,
                        attn_implementation="sdpa",
                    )
                    model.eval()
                except (
                    OSError,
                    RuntimeError,
                    ValueError,
                    ImportError,
                ) as error:
                    raise EmbeddingError(
                        "Ruriの読み込みに失敗しました。"
                    ) from error
                self._model = model
                _logger.info(f"Model ready: {_MODEL}")
            return self._model

    def chunks(self, text: str) -> Iterator[str]:
        self._load()
        tokens = self._tokenizer.encode(text, add_special_tokens=False).ids

        chunk_step = _CHUNK_SIZE_TOKENS - _CHUNK_OVERLAP_TOKENS
        for start in range(0, len(tokens), chunk_step):
            end = start + _CHUNK_SIZE_TOKENS
            yield self._tokenizer.decode(
                tokens[start:end], skip_special_tokens=True
            )
            if end >= len(tokens):
                break

    def embed(self, text: str) -> list[float]:
        model = self._load()
        import torch

        token_ids = self._tokenizer.encode(text).ids

        if len(token_ids) > _MODEL_MAX_INPUT_TOKENS:
            final_token = token_ids[-1:]
            token_ids = token_ids[: _MODEL_MAX_INPUT_TOKENS - 1] + final_token

        with self._lock, torch.inference_mode():
            ids = torch.tensor([token_ids], device="cpu")
            try:
                output = model(
                    input_ids=ids, attention_mask=torch.ones_like(ids)
                )
            except RuntimeError as error:
                raise EmbeddingError("Ruriの推論に失敗しました。") from error
            vector = output.last_hidden_state[0].mean(dim=0)
            norm = torch.linalg.vector_norm(vector)
            if (
                vector.shape != (_EMBEDDING_DIMENSIONS,)
                or not torch.isfinite(norm)
                or norm == 0
            ):
                raise EmbeddingError("検索ベクトルが不正です。")
            return (vector / norm).tolist()
