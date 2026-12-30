"""F0: embedding model and dimension come from config, and every AI request has a timeout."""

import pytest

import src.utils.embedding_client as embedding_client
import src.utils.llm_client as llm_client
from src.utils.api_settings import (
    DEFAULT_REQUEST_TIMEOUT_SECONDS,
    REQUEST_TIMEOUT_ENV,
    request_timeout_seconds,
)
from src.utils.embedding_client import OpenAIEmbeddingClient


@pytest.fixture
def live_config(monkeypatch):
    """A real-client configuration with fake values, so no network call is made."""
    monkeypatch.delenv("JOBMATE_DEMO", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    monkeypatch.setenv("BASE_URL", "https://api.example.com/v1")
    monkeypatch.setenv("EMBEDDING_MODEL_NAME", "test-embedding-model")
    monkeypatch.setenv("EMBEDDING_DIMENSION", "8")
    monkeypatch.delenv(REQUEST_TIMEOUT_ENV, raising=False)
    # Stop load_dotenv from refilling values from the real .env file.
    monkeypatch.setattr(embedding_client, "load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.setattr(llm_client, "load_dotenv", lambda *args, **kwargs: False, raising=False)


class RecordingOpenAI:
    calls: list[dict] = []

    def __init__(self, **kwargs):
        RecordingOpenAI.calls.append(kwargs)


@pytest.fixture
def recording_openai(monkeypatch):
    RecordingOpenAI.calls = []
    monkeypatch.setattr(embedding_client, "OpenAI", RecordingOpenAI)
    monkeypatch.setattr(llm_client, "OpenAI", RecordingOpenAI)
    return RecordingOpenAI


def test_missing_embedding_model_name_is_refused(live_config, monkeypatch):
    monkeypatch.delenv("EMBEDDING_MODEL_NAME")

    with pytest.raises(ValueError, match="EMBEDDING_MODEL_NAME is missing"):
        OpenAIEmbeddingClient()


def test_missing_embedding_dimension_is_refused(live_config, monkeypatch):
    monkeypatch.delenv("EMBEDDING_DIMENSION")

    with pytest.raises(ValueError, match="EMBEDDING_DIMENSION is missing"):
        OpenAIEmbeddingClient()


@pytest.mark.parametrize("bad_value", ["0", "-4", "abc", "3.5"])
def test_invalid_embedding_dimension_is_refused(live_config, monkeypatch, bad_value):
    monkeypatch.setenv("EMBEDDING_DIMENSION", bad_value)

    with pytest.raises(ValueError, match="positive whole number"):
        OpenAIEmbeddingClient()


def test_valid_config_reports_openai_provider_and_configured_values(live_config, recording_openai):
    client = OpenAIEmbeddingClient()

    assert client.provider == "openai"
    assert client.model_name == "test-embedding-model"
    assert client.dimension == 8


def test_embedding_client_uses_default_timeout_and_its_own_retry_count(live_config, recording_openai):
    OpenAIEmbeddingClient()

    assert len(recording_openai.calls) == 1
    kwargs = recording_openai.calls[0]
    assert kwargs["timeout"] == DEFAULT_REQUEST_TIMEOUT_SECONDS == 60.0
    assert kwargs["max_retries"] == embedding_client.EMBEDDING_MAX_RETRIES == 2


def test_llm_client_has_timeout_and_no_hidden_sdk_retries(live_config, recording_openai):
    llm_client.OpenAIClient(allow_paid_call=True)

    kwargs = recording_openai.calls[-1]
    assert kwargs["timeout"] == 60.0
    assert kwargs["max_retries"] == 0


def test_timeout_override_is_applied_to_both_clients(live_config, recording_openai, monkeypatch):
    monkeypatch.setenv(REQUEST_TIMEOUT_ENV, "12.5")

    OpenAIEmbeddingClient()
    llm_client.OpenAIClient(allow_paid_call=True)

    assert [call["timeout"] for call in recording_openai.calls] == [12.5, 12.5]


def test_unset_timeout_uses_default(monkeypatch):
    monkeypatch.delenv(REQUEST_TIMEOUT_ENV, raising=False)
    assert request_timeout_seconds() == 60.0


@pytest.mark.parametrize("bad_value", ["soon", "0", "-1", "300.5", "1e9"])
def test_invalid_timeout_is_refused(monkeypatch, bad_value):
    monkeypatch.setenv(REQUEST_TIMEOUT_ENV, bad_value)

    with pytest.raises(ValueError, match=REQUEST_TIMEOUT_ENV):
        request_timeout_seconds()


def test_timeout_at_the_maximum_is_accepted(monkeypatch):
    monkeypatch.setenv(REQUEST_TIMEOUT_ENV, "300")

    assert request_timeout_seconds() == 300.0


def test_wrong_length_vector_from_provider_is_rejected(live_config, recording_openai):
    client = OpenAIEmbeddingClient()

    class FakeResponse:
        data = [type("Item", (), {"embedding": [0.1, 0.2, 0.3]})()]

    client.client = type(
        "FakeSDK",
        (),
        {"embeddings": type("Embeddings", (), {"create": staticmethod(lambda **kwargs: FakeResponse())})()},
    )()

    with pytest.raises(ValueError, match="returned 3 numbers"):
        client.embed_text("hello")
