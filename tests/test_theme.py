from pathlib import Path

from streamlit.testing.v1 import AppTest

from src.auth.users import create_account
from src.ui.theme import LIGHT_THEME_CSS, THEME_SWITCH_KEY, THEME_TOGGLE_KEY

APP_PATH = str(Path(__file__).resolve().parents[1] / "src" / "ui" / "streamlit_app.py")
EMAIL = "theme.tester@example.com"
PASSWORD = "correct-horse-battery"


def _signed_in_app(tmp_path, monkeypatch) -> AppTest:
    users_path = tmp_path / "users.json"
    monkeypatch.setenv("JOBMATE_DB_URL", f"sqlite:///{users_path.as_posix()}")
    create_account(EMAIL, PASSWORD)
    at = AppTest.from_file(APP_PATH, default_timeout=120).run()
    next(b for b in at.button if b.label == "Log in").click().run()
    at.text_input(key="login_email").input(EMAIL)
    at.text_input(key="login_password").input(PASSWORD)
    at.button(key="auth_submit").click().run()
    return at


def test_theme_switch_flips_between_light_and_dark_without_errors(tmp_path, monkeypatch):
    at = _signed_in_app(tmp_path, monkeypatch)

    assert len(at.exception) == 0
    assert at.session_state.get(THEME_TOGGLE_KEY, False) is False

    at.button(key=THEME_SWITCH_KEY).click().run()
    assert len(at.exception) == 0
    assert at.session_state[THEME_TOGGLE_KEY] is True

    at.button(key=THEME_SWITCH_KEY).click().run()
    assert len(at.exception) == 0
    assert at.session_state[THEME_TOGGLE_KEY] is False


def test_light_theme_css_is_a_style_block():
    assert LIGHT_THEME_CSS.strip().startswith("<style>")
    assert LIGHT_THEME_CSS.strip().endswith("</style>")
