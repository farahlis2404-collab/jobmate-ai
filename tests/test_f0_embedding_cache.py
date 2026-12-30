"""F0: unchanged text is embedded once per account and model, and the cache never mixes accounts."""

import json
import logging
import os
import threading

import pytest

import src.utils.embedding_cache as embedding_cache_module
from src.tools.owner_paths import embedding_cache_path, owner_key
from src.utils.embedding_cache import CachedEmbeddingClient

ALICE = "alice-cache@example.com"
BOB = "bob-cache@example.com"


class CountingEmbedder:
    provider = "openai"
    model_name = "text-embedding-test"
    dimension = 3

    def __init__(self):
        self.texts = []

    def embed_text(self, text: str) -> list[float]:
        self.texts.append(text)
        return [float(len(text)), 1.0, 0.0]


def _cache_for(tmp_path, owner: str, embedder: CountingEmbedder) -> CachedEmbeddingClient:
    path = embedding_cache_path(owner_key(owner), embedder.provider, embedder.model_name, root=tmp_path)
    return CachedEmbeddingClient(embedder, path)


def test_the_same_text_is_embedded_only_once(tmp_path):
    embedder = CountingEmbedder()
    cached = _cache_for(tmp_path, ALICE, embedder)

    first = cached.embed_text("Data analyst job")
    second = cached.embed_text("Data analyst job")

    assert first == second
    assert embedder.texts == ["Data analyst job"]


def test_vectors_survive_a_new_client_on_the_same_file(tmp_path):
    embedder = CountingEmbedder()
    _cache_for(tmp_path, ALICE, embedder).embed_text("Backend role")

    later = CountingEmbedder()
    vector = _cache_for(tmp_path, ALICE, later).embed_text("Backend role")

    assert later.texts == []
    assert vector == [float(len("Backend role")), 1.0, 0.0]


def test_each_account_pays_for_its_own_embedding(tmp_path):
    alice_embedder = CountingEmbedder()
    bob_embedder = CountingEmbedder()

    _cache_for(tmp_path, ALICE, alice_embedder).embed_text("Shared posting text")
    _cache_for(tmp_path, BOB, bob_embedder).embed_text("Shared posting text")

    assert alice_embedder.texts == ["Shared posting text"]
    assert bob_embedder.texts == ["Shared posting text"]


def test_account_cache_files_are_separate(tmp_path):
    alice_path = embedding_cache_path(owner_key(ALICE), "openai", "m", root=tmp_path)
    bob_path = embedding_cache_path(owner_key(BOB), "openai", "m", root=tmp_path)

    CachedEmbeddingClient(CountingEmbedder(), alice_path).embed_text("only alice")

    assert alice_path.is_file()
    assert not bob_path.exists()
    assert "only alice" not in alice_path.read_text(encoding="utf-8")


def test_a_damaged_cache_file_is_rebuilt_not_trusted(tmp_path):
    embedder = CountingEmbedder()
    path = embedding_cache_path(owner_key(ALICE), "openai", "m", root=tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text("{not valid json", encoding="utf-8")

    cached = CachedEmbeddingClient(embedder, path)

    assert cached.embed_text("text") == [4.0, 1.0, 0.0]
    assert embedder.texts == ["text"]
    assert isinstance(json.loads(path.read_text(encoding="utf-8")), dict)


def test_a_cache_file_that_is_not_an_object_is_ignored(tmp_path):
    embedder = CountingEmbedder()
    path = embedding_cache_path(owner_key(ALICE), "openai", "m", root=tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text("[1, 2, 3]", encoding="utf-8")

    CachedEmbeddingClient(embedder, path).embed_text("text")

    assert embedder.texts == ["text"]


def test_a_changed_dimension_never_reuses_an_old_vector(tmp_path):
    path = embedding_cache_path(owner_key(ALICE), "openai", "m", root=tmp_path)
    first = CountingEmbedder()
    first.dimension = 3
    CachedEmbeddingClient(first, path).embed_text("same text")

    second = CountingEmbedder()
    second.dimension = 5
    vector = CachedEmbeddingClient(second, path).embed_text("same text")

    assert second.texts == ["same text"], "a new dimension must trigger a fresh embedding"
    assert len(vector) == 3  # CountingEmbedder returns three numbers regardless of its advertised dimension


def test_a_returned_vector_cannot_change_the_cache(tmp_path):
    cached = _cache_for(tmp_path, ALICE, CountingEmbedder())
    vector = cached.embed_text("abc")
    vector[0] = 999.0

    assert cached.embed_text("abc")[0] == 3.0


def test_no_temporary_file_is_left_behind(tmp_path):
    cached = _cache_for(tmp_path, ALICE, CountingEmbedder())
    cached.embed_text("one")
    cached.embed_text("two")

    leftovers = [item for item in cached._cache_path.parent.iterdir() if item.suffix == ".tmp"]
    assert leftovers == []


# ---- concurrent writes ------------------------------------------------------

def _temporary_files(folder) -> list:
    return [item for item in folder.iterdir() if item.name.endswith(".tmp")]


def test_an_entry_saved_by_another_instance_is_not_overwritten(tmp_path):
    # Both instances load the empty file before either saves: the classic lost-update case.
    path = embedding_cache_path(owner_key(ALICE), "openai", "m", root=tmp_path)
    first = CachedEmbeddingClient(CountingEmbedder(), path)
    second = CachedEmbeddingClient(CountingEmbedder(), path)

    first.embed_text("written by first")
    second.embed_text("written by second")

    stored = json.loads(path.read_text(encoding="utf-8"))
    assert len(stored) == 2

    later = CountingEmbedder()
    reader = CachedEmbeddingClient(later, path)
    reader.embed_text("written by first")
    reader.embed_text("written by second")
    assert later.texts == []


def test_simultaneous_writers_leave_a_valid_cache_and_no_temporary_files(tmp_path):
    path = embedding_cache_path(owner_key(ALICE), "openai", "m", root=tmp_path)
    writers = 8
    texts_per_writer = 5
    start = threading.Barrier(writers)
    errors: list[BaseException] = []

    def write_many(writer: int) -> None:
        try:
            cached = CachedEmbeddingClient(CountingEmbedder(), path)
            start.wait()
            for number in range(texts_per_writer):
                cached.embed_text(f"writer {writer} text {number}")
        except BaseException as error:  # surfaced below so a thread failure fails the test
            errors.append(error)

    threads = [threading.Thread(target=write_many, args=(index,)) for index in range(writers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    stored = json.loads(path.read_text(encoding="utf-8"))  # must still be valid JSON
    assert isinstance(stored, dict) and stored
    assert all(isinstance(vector, list) and len(vector) == 3 for vector in stored.values())
    assert _temporary_files(path.parent) == []


# ---- incomplete and failed writes -------------------------------------------

def test_a_failed_replace_keeps_the_old_cache_and_returns_the_vector(tmp_path, monkeypatch, caplog):
    path = embedding_cache_path(owner_key(ALICE), "openai", "m", root=tmp_path)
    CachedEmbeddingClient(CountingEmbedder(), path).embed_text("old text")
    before = path.read_bytes()

    def replace_fails(source, destination):
        raise OSError("simulated failure while replacing the cache")

    monkeypatch.setattr(embedding_cache_module.os, "replace", replace_fails)
    cached = CachedEmbeddingClient(CountingEmbedder(), path)

    with caplog.at_level(logging.WARNING, logger="src.utils.embedding_cache"):
        vector = cached.embed_text("new text")

    assert vector == [float(len("new text")), 1.0, 0.0]
    assert path.read_bytes() == before
    assert _temporary_files(path.parent) == []
    assert "not saved" in caplog.text


def test_a_cache_folder_that_cannot_be_created_does_not_break_embedding(tmp_path, caplog):
    blocker = tmp_path / "not_a_folder"
    blocker.write_text("a file where the cache folder should be", encoding="utf-8")
    path = blocker / "openai_m.json"
    cached = CachedEmbeddingClient(CountingEmbedder(), path)

    with caplog.at_level(logging.WARNING, logger="src.utils.embedding_cache"):
        vector = cached.embed_text("text")

    assert vector == [float(len("text")), 1.0, 0.0]
    assert "not saved" in caplog.text


def test_a_truncated_cache_file_is_ignored_and_rewritten(tmp_path):
    path = embedding_cache_path(owner_key(ALICE), "openai", "m", root=tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text('{"abc": [0.1, 0.2', encoding="utf-8")  # cut off mid-write

    embedder = CountingEmbedder()
    CachedEmbeddingClient(embedder, path).embed_text("fresh")

    assert embedder.texts == ["fresh"]
    assert isinstance(json.loads(path.read_text(encoding="utf-8")), dict)


def test_an_unreadable_cache_file_is_ignored_not_fatal(tmp_path, monkeypatch, caplog):
    path = embedding_cache_path(owner_key(ALICE), "openai", "m", root=tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text("{}", encoding="utf-8")

    def read_fails(self, *args, **kwargs):
        raise PermissionError("simulated: file locked by another program")

    monkeypatch.setattr(type(path), "read_text", read_fails)
    embedder = CountingEmbedder()
    with caplog.at_level(logging.WARNING, logger="src.utils.embedding_cache"):
        vector = CachedEmbeddingClient(embedder, path).embed_text("text")

    assert vector == [float(len("text")), 1.0, 0.0]
    assert "could not be read" in caplog.text

