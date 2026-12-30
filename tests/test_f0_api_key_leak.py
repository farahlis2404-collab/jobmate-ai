"""F0: the API key never reaches the embedding cache files.

Scope: this covers cache storage only. Reports and logs are NOT covered here.
The key is a dummy sentinel, never a real credential.
"""

import json
import os
import re

import pytest

import src.utils.embedding_client as embedding_client
from src.tools.owner_paths import embedding_cache_path, owner_key
from src.utils.embedding_cache import CachedEmbeddingClient

SENTINEL_KEY = "sentinel-key-for-leak-test-0000"
ACCOUNT = "leak-test@example.com"
SHA256_HEX = re.compile(r"^[0-9a-f]{64}$")


class _FakeEmbeddings:
    def create(self, **kwargs):
        vector = [0.25] * 8
        return type("Response", (), {"data": [type("Item", (), {"embedding": vector})()]})()


def test_api_key_is_not_written_to_cache_files(tmp_path, monkeypatch):
    monkeypatch.delenv("JOBMATE_DEMO", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", SENTINEL_KEY)
    monkeypatch.setenv("BASE_URL", "https://api.example.com/v1")
    monkeypatch.setenv("EMBEDDING_MODEL_NAME", "leak-test-model")
    monkeypatch.setenv("EMBEDDING_DIMENSION", "8")
    monkeypatch.setattr(embedding_client, "load_dotenv", lambda *args, **kwargs: False)

    live = embedding_client.OpenAIEmbeddingClient()  # builds the SDK client with the sentinel key; no network call
    live.client = type("FakeSDK", (), {"embeddings": _FakeEmbeddings()})()

    cache_path = embedding_cache_path(owner_key(ACCOUNT), live.provider, live.model_name, root=tmp_path)
    cached = CachedEmbeddingClient(live, cache_path)
    cached.embed_text("A posting that will be cached")

    written = [item for item in tmp_path.rglob("*") if item.is_file()]
    assert written, "the cache write should have produced a file"
    for item in written:
        assert SENTINEL_KEY.encode("utf-8") not in item.read_bytes(), f"API key found in {item.name}"


def test_cache_persists_only_hashed_keys_and_vectors(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", SENTINEL_KEY)
    monkeypatch.setenv("BASE_URL", "https://api.example.com/v1")
    monkeypatch.setenv("EMBEDDING_MODEL_NAME", "leak-test-model")
    monkeypatch.setenv("EMBEDDING_DIMENSION", "8")
    monkeypatch.delenv("JOBMATE_DEMO", raising=False)
    monkeypatch.setattr(embedding_client, "load_dotenv", lambda *args, **kwargs: False)

    live = embedding_client.OpenAIEmbeddingClient()
    live.client = type("FakeSDK", (), {"embeddings": _FakeEmbeddings()})()
    cache_path = embedding_cache_path(owner_key(ACCOUNT), live.provider, live.model_name, root=tmp_path)
    CachedEmbeddingClient(live, cache_path).embed_text("Another posting")

    stored = json.loads(cache_path.read_text(encoding="utf-8"))
    assert len(stored) == 1
    for key, vector in stored.items():
        assert SHA256_HEX.match(key), "cache keys must be sha256 hex digests, not raw text"
        assert vector == [0.25] * 8
    assert "Another posting" not in cache_path.read_text(encoding="utf-8")


def _leaking_save(self) -> None:
    """Deliberately leaking implementation, used only by the red-check below.

    It writes the API key into the cache file. The real implementation never does this.
    """
    self._cache_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"_debug": os.environ["OPENAI_API_KEY"], **self._vectors}
    self._cache_path.write_text(json.dumps(payload), encoding="utf-8")


def test_the_leak_test_fails_against_a_leaking_cache(tmp_path, monkeypatch):
    # Red-check: the real leakage test must FAIL when the cache really writes the key.
    # The patch is limited to this test and is undone afterwards.
    monkeypatch.setattr(CachedEmbeddingClient, "_save", _leaking_save)

    with pytest.raises(AssertionError, match="API key found"):
        test_api_key_is_not_written_to_cache_files(tmp_path, monkeypatch)
