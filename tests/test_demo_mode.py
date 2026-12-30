from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.utils.demo_mode import DEMO_EMAIL, DEMO_ENV_VAR, can_upload_resume, is_demo_mode
from src.utils.embedding_client import OpenAIEmbeddingClient
from src.utils.llm_client import OpenAIClient

APP_PATH = str(Path(__file__).resolve().parents[1] / "src" / "ui" / "streamlit_app.py")
RESUME_PROMPT = "You are a resume parsing assistant. Return JSON.\nResume: ..."


@pytest.fixture
def demo_on(monkeypatch):
    monkeypatch.setenv(DEMO_ENV_VAR, "1")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("BASE_URL", raising=False)


def test_demo_mode_is_off_by_default(monkeypatch):
    monkeypatch.delenv(DEMO_ENV_VAR, raising=False)

    assert is_demo_mode() is False


def test_demo_mode_reads_common_true_values(monkeypatch):
    monkeypatch.setenv(DEMO_ENV_VAR, "true")

    assert is_demo_mode() is True


def test_demo_llm_answers_without_any_api_key(demo_on):
    answer = OpenAIClient().generate_text(RESUME_PROMPT)

    assert "Example University" in answer


def test_owner_can_call_the_paid_llm_in_demo_mode(demo_on, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
    monkeypatch.setenv("BASE_URL", "https://api.example.com/v1")

    client = OpenAIClient(allow_paid_call=True)

    assert client._demo_client is None


def test_demo_mode_refuses_real_embeddings(demo_on):
    with pytest.raises(ValueError, match="demo mode"):
        OpenAIEmbeddingClient()


def test_only_the_demo_account_is_locked_out_of_uploads():
    assert can_upload_resume("farah@test.com") is True
    assert can_upload_resume(DEMO_EMAIL) is False


def test_demo_landing_stays_and_get_started_enters_the_demo(demo_on):
    at = AppTest.from_file(APP_PATH, default_timeout=120).run()

    assert len(at.exception) == 0
    assert any(b.key == "land_nav_start_btn" and b.label == "Try the demo" for b in at.button)
    assert any(b.key == "land_nav_signin_btn" and b.label == "Log in" for b in at.button)

    at.button(key="land_nav_start_btn").click().run()

    assert len(at.exception) == 0
    assert any(b.key == "signout_side" for b in at.button)


def test_demo_log_in_is_owner_password_only_without_sign_up(demo_on):
    at = AppTest.from_file(APP_PATH, default_timeout=120).run()

    at.button(key="land_nav_signin_btn").click().run()

    assert len(at.exception) == 0
    assert any(b.key == "auth_submit" for b in at.button)
    assert not any(b.key == "auth_to_signup" for b in at.button)
