"""Keeps embedding vectors on disk, per account, so unchanged text is embedded once.

Only the real (paid) embedding client is wrapped. The mock client is free and stays cache-free,
so the test suite never writes cache files.

Writes are safe under concurrency and failure:
- each save writes to its own uniquely named temporary file, then replaces the cache atomically;
- before each save the file on disk is merged in, so entries written by another instance survive;
- a failed save removes its temporary file, leaves the existing cache unchanged, and does not
  lose the vector the caller asked for.

There is no eviction policy yet: the file grows with every distinct text embedded.
"""

import hashlib
import json
import logging
import os
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)

CACHE_TEMPORARY_SUFFIX = ".tmp"


class CachedEmbeddingClient:
    def __init__(self, client, cache_path: Path):
        self._client = client
        self._cache_path = Path(cache_path)
        self.provider = client.provider
        self.model_name = client.model_name
        self.dimension = client.dimension
        self._vectors = _read_cache_file(self._cache_path)

    def embed_text(self, text: str) -> list[float]:
        key = self._key(text)
        if key in self._vectors:
            return list(self._vectors[key])

        vector = self._client.embed_text(text)
        self._vectors = {**self._vectors, key: vector}
        try:
            self._save()
        except (OSError, TypeError, ValueError) as error:
            # The vector is good, so the caller still gets it. Only the saving is lost.
            logger.warning("Embedding cache was not saved (%s). The vector is still used.", error)
        return list(vector)

    def _key(self, text: str) -> str:
        # The dimension is part of the key: a vector of another size must never be reused.
        basis = f"{self.provider}|{self.model_name}|{self.dimension}|{text}"
        return hashlib.sha256(basis.encode("utf-8")).hexdigest()

    def _save(self) -> None:
        # Keep entries another instance saved since this one loaded the file.
        self._vectors = {**_read_cache_file(self._cache_path), **self._vectors}
        payload = json.dumps(self._vectors)

        self._cache_path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            dir=self._cache_path.parent,
            prefix=self._cache_path.name + ".",
            suffix=CACHE_TEMPORARY_SUFFIX,
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(payload)
            os.replace(temporary_name, self._cache_path)
        except BaseException:
            _remove_quietly(temporary_name)
            raise


def _read_cache_file(path: Path) -> dict:
    """Entries on disk, or {} when the file is missing, unreadable or damaged.

    A damaged cache is only slower, never wrong: it is rebuilt from scratch on the next save.
    """
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        logger.warning("Embedding cache could not be read (%s). It will be rebuilt.", error)
        return {}
    return data if isinstance(data, dict) else {}


def _remove_quietly(path: str) -> None:
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass
