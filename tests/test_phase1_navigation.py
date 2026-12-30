from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.ui.auth_page import SIGNED_IN_KEY

PAGE_FUNCTIONS = (
    "page_dashboard",
    "page_job_finder",
    "page_tracker",
    "page_saved_jobs",
    "page_activity",
    "page_profile",
    "page_ai_assistant",
    "page_interview_prep",
    "page_skills_gap",
    "page_my_profile",
    "page_settings",
)

MAIN_MENU_LABELS = (
    "Overview",
    "Find Jobs",
    "Applications",
    "Saved Jobs",
    "Activity",
    "Resume Studio",
    "AI Career Coach",
    "Interview Preparation",
    "Skills Gap Analysis",
)
ACCOUNT_LABELS = ("My Profile", "Settings")


def _page_script(function_name: str) -> str:
    return (
        "from src.ui.page_views import *\n"
        "from src.ui.workspace_pages import *\n"
        f"{function_name}()\n"
    )


@pytest.mark.parametrize("function_name", PAGE_FUNCTIONS)
def test_page_renders_without_exception(function_name):
    at = AppTest.from_string(_page_script(function_name), default_timeout=60).run()

    assert [error.value for error in at.exception] == []


def test_sidebar_shows_nine_main_items_and_two_account_items():
    app_path = Path(__file__).resolve().parents[1] / "src" / "ui" / "streamlit_app.py"
    at = AppTest.from_file(str(app_path), default_timeout=60)
    at.session_state[SIGNED_IN_KEY] = "tester@example.com"
    at.run()

    assert [error.value for error in at.exception] == []
    labels = [button.label for button in at.button if button.key and button.key.startswith("nav_")]
    expected = [f"{label}" for label in MAIN_MENU_LABELS + ACCOUNT_LABELS]
    for expected_label in expected:
        assert any(expected_label in label for label in labels), expected_label
    assert len(labels) == len(MAIN_MENU_LABELS) + len(ACCOUNT_LABELS)
