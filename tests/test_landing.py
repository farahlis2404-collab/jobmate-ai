from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.auth.users import create_account
from src.ui.landing import VIEW_KEY, VIEW_SIGNIN, VIEW_SIGNUP

APP_PATH = str(Path(__file__).resolve().parents[1] / "src" / "ui" / "streamlit_app.py")
EMAIL = "student@example.com"
PASSWORD = "correct-horse-battery"


@pytest.fixture
def users_file(tmp_path, monkeypatch):
    path = tmp_path / "users.json"
    monkeypatch.setenv("JOBMATE_DB_URL", f"sqlite:///{path.as_posix()}")
    create_account(EMAIL, PASSWORD)
    return path


def _click(at, label):
    next(b for b in at.button if b.label == label).click().run()


def test_app_starts_on_landing_page():
    at = AppTest.from_file(APP_PATH, default_timeout=120).run()

    assert len(at.exception) == 0
    assert any(b.label == "Get started" for b in at.button)
    assert not any(b.label == "Analyze Job" for b in at.button)


def test_get_started_shows_sign_in_page_not_the_app(users_file):
    at = AppTest.from_file(APP_PATH, default_timeout=120).run()
    _click(at, "Get started")

    assert len(at.exception) == 0
    assert at.session_state[VIEW_KEY] == VIEW_SIGNUP
    assert any(b.label == "Create account" for b in at.button)
    assert any(b.label == "Log in instead" for b in at.button)
    assert not any(b.label == "Analyze Job" for b in at.button)


def test_signup_sends_new_user_to_login_not_the_app(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBMATE_DB_URL", f"sqlite:///{(tmp_path / 'users.db').as_posix()}")
    at = AppTest.from_file(APP_PATH, default_timeout=120).run()
    _click(at, "Get started")
    at.text_input(key="signup_email").input("new.user@example.com")
    at.text_input(key="signup_password").input(PASSWORD)
    at.text_input(key="signup_confirm").input(PASSWORD)
    at.button(key="auth_submit").click().run()

    assert len(at.exception) == 0
    assert at.session_state[VIEW_KEY] == VIEW_SIGNIN
    assert any(b.label == "Log in" for b in at.button)
    assert not any(b.label == "Analyze Job" for b in at.button)


def test_wrong_password_is_rejected(users_file):
    at = AppTest.from_file(APP_PATH, default_timeout=120).run()
    _click(at, "Log in")
    at.text_input(key="login_email").input(EMAIL)
    at.text_input(key="login_password").input("wrong-password")
    at.button(key="auth_submit").click().run()

    assert len(at.exception) == 0
    assert any("incorrect" in e.value for e in at.error)
    assert not any(b.label == "Analyze Job" for b in at.button)


def test_correct_login_opens_the_app(users_file):
    at = AppTest.from_file(APP_PATH, default_timeout=120).run()
    _click(at, "Log in")
    at.text_input(key="login_email").input(EMAIL)
    at.text_input(key="login_password").input(PASSWORD)
    at.button(key="auth_submit").click().run()

    assert len(at.exception) == 0
    assert any(b.key == "signout_side" for b in at.button)
    shows_dashboard = any("Overview" in h.value for h in at.subheader) or any(
        "Overview" in m.value for m in at.markdown
    )
    assert shows_dashboard
