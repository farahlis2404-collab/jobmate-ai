import pytest

from src.utils import llm_client

REAL_KEY = "sk-test-real-looking-key"
REAL_URL = "https://api.example.com/v1"


@pytest.fixture
def no_dotenv(monkeypatch):
    """Stop load_dotenv from re-filling variables from the project's .env file."""
    monkeypatch.setattr(llm_client, "load_dotenv", lambda: None)


def test_config_ok_when_key_and_url_are_real(monkeypatch, no_dotenv):
    monkeypatch.setenv("OPENAI_API_KEY", REAL_KEY)
    monkeypatch.setenv("BASE_URL", REAL_URL)

    assert llm_client.llm_config_problem() is None


def test_missing_key_is_reported(monkeypatch, no_dotenv):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("BASE_URL", REAL_URL)

    assert "OPENAI_API_KEY" in llm_client.llm_config_problem()


def test_placeholder_key_is_reported(monkeypatch, no_dotenv):
    monkeypatch.setenv("OPENAI_API_KEY", "your_api_key_here")
    monkeypatch.setenv("BASE_URL", REAL_URL)

    assert "OPENAI_API_KEY" in llm_client.llm_config_problem()


def test_placeholder_base_url_is_reported(monkeypatch, no_dotenv):
    monkeypatch.setenv("OPENAI_API_KEY", REAL_KEY)
    monkeypatch.setenv("BASE_URL", "your_base_url_here")

    assert "BASE_URL" in llm_client.llm_config_problem()


def test_base_url_without_scheme_is_reported(monkeypatch, no_dotenv):
    monkeypatch.setenv("OPENAI_API_KEY", REAL_KEY)
    monkeypatch.setenv("BASE_URL", "api.example.com/v1")

    assert "http://" in llm_client.llm_config_problem()


def test_openai_client_refuses_placeholder_base_url(monkeypatch, no_dotenv):
    monkeypatch.setenv("OPENAI_API_KEY", REAL_KEY)
    monkeypatch.setenv("BASE_URL", "your_base_url_here")

    with pytest.raises(ValueError, match="BASE_URL"):
        llm_client.OpenAIClient()
