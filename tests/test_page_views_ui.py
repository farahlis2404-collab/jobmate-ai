"""Headless UI tests for the page render functions in page_views.py.

Workflows that call an LLM or embedding API are replaced with fakes, so no test spends money.
"""

from streamlit.testing.v1 import AppTest

from src.db.stores import DbApplicationStore
from src.tools.application_tracker import ApplicationTracker
from src.tools.contact_details import CONTACT_KEY
from src.ui import page_views as pv
from src.ui.profile_form import CONTACT_WIDGET_KEYS
from src.utils.demo_mode import DEMO_EMAIL

OWNER = "page-owner@example.com"
NEW_ACCOUNT = "new-account@example.com"


def _run_page(page_name: str, email: str) -> AppTest:
    source = (
        "import streamlit as st\n"
        "import src.ui.page_views as pv\n"
        f"st.session_state['signed_in_email'] = {email!r}\n"
        f"pv.{page_name}()\n"
    )
    app = AppTest.from_string(source, default_timeout=90)
    app.run()
    return app


def _button(app: AppTest, label: str):
    return next(button for button in app.button if button.label == label)


def _markdown_contains(app: AppTest, text: str) -> bool:
    return any(text in element.value for element in app.markdown)


def _seed_application(app_id: str, company: str) -> None:
    ApplicationTracker(DbApplicationStore(OWNER)).add_application({
        "id": app_id,
        "company": company,
        "role": "Analyst",
        "status": "applied",
        "match_score": 0.65,
        "notes": [],
        "created_at": "2026-12-01 10:00:00",
        "updated_at": "2026-12-01 10:00:00",
    })


def test_dashboard_renders_for_an_account_with_no_data():
    app = _run_page("page_dashboard", NEW_ACCOUNT)

    assert not app.exception
    assert any("later phases" in caption.value for caption in app.caption)


def test_dashboard_renders_saved_applications_for_the_signed_in_account():
    _seed_application("dash-1", "DashCo")

    app = _run_page("page_dashboard", OWNER)

    assert not app.exception
    assert _markdown_contains(app, "Welcome back")


def test_tracker_page_has_applications_and_history_tabs():
    app = _run_page("page_tracker", NEW_ACCOUNT)

    assert not app.exception
    assert len(app.tabs) == 2


def test_history_says_no_analyses_exist_for_a_new_account():
    app = _run_page("page_tracker", NEW_ACCOUNT)

    assert any("No saved analyses yet" in info.value for info in app.info)


def test_memory_question_shows_the_answer_from_the_workflow(monkeypatch):
    monkeypatch.setattr(
        pv,
        "run_application_memory_query",
        lambda **kwargs: {"query": kwargs["query"], "retrieved_results": [], "answer": "FAKE MEMORY ANSWER"},
    )
    app = _run_page("page_tracker", OWNER)

    _button(app, "Ask Memory").click().run()

    assert not app.exception
    assert _markdown_contains(app, "FAKE MEMORY ANSWER")
    assert any("No relevant applications found." in info.value for info in app.info)


def test_memory_question_failure_shows_the_error_title(monkeypatch):
    def broken(**kwargs):
        raise RuntimeError("retrieval backend down")

    monkeypatch.setattr(pv, "run_application_memory_query", broken)
    app = _run_page("page_tracker", OWNER)

    _button(app, "Ask Memory").click().run()

    assert any(error.value == "Application memory query failed." for error in app.error)


def test_resume_upload_is_locked_for_the_shared_demo_account(monkeypatch, tmp_path):
    monkeypatch.setattr(pv, "EXPORT_ROOT", tmp_path)
    app = _run_page("page_profile", DEMO_EMAIL)

    assert not app.exception
    assert any("owner account only" in caption.value for caption in app.caption)
    assert _button(app, "Parse Resume").disabled is True


def test_parse_resume_without_a_file_asks_for_one(monkeypatch, tmp_path):
    monkeypatch.setattr(pv, "EXPORT_ROOT", tmp_path)
    app = _run_page("page_profile", OWNER)

    _button(app, "Parse Resume").click().run()

    assert any(error.value == "Please upload a resume file first." for error in app.error)


def test_save_profile_sends_the_form_values_to_the_profile_service(monkeypatch, tmp_path):
    saved = {}
    monkeypatch.setattr(pv, "EXPORT_ROOT", tmp_path)
    monkeypatch.setattr(pv, "save_profile", lambda owner, name, profile: saved.update(owner=owner, name=name, profile=profile))
    app = _run_page("page_profile", OWNER)

    app.text_input(key=CONTACT_WIDGET_KEYS["name"]).input("Farah Alisa").run()
    _button(app, "Save Profile").click().run()

    assert not app.exception
    assert saved["owner"] == OWNER
    assert saved["name"] == "default_profile"
    assert saved["profile"][CONTACT_KEY]["name"] == "Farah Alisa"
    assert "Python" in saved["profile"]["skills"]["programming"]
    assert any("saved to your account" in success.value for success in app.success)


def test_agent_runs_and_shows_the_final_answer(monkeypatch):
    calls = []

    def fake_react(**kwargs):
        calls.append(kwargs)
        return {"final_answer": "AGENT FINAL ANSWER", "observations": [], "completed_actions": []}

    monkeypatch.setattr(pv, "llm_config_problem", lambda: None)
    monkeypatch.setattr(pv, "run_react_workflow", fake_react)
    app = _run_page("page_ai_assistant", OWNER)

    _button(app, "Run Agent").click().run()

    assert not app.exception
    assert len(calls) == 1
    assert calls[0]["tracker_store"].owner_email == OWNER
    assert _markdown_contains(app, "AGENT FINAL ANSWER")


def test_agent_refuses_a_live_run_without_a_valid_key(monkeypatch):
    calls = []
    monkeypatch.setattr(pv, "llm_config_problem", lambda: "OPENAI_API_KEY is missing or still a placeholder.")
    monkeypatch.setattr(pv, "run_react_workflow", lambda **kwargs: calls.append(kwargs) or {})
    app = _run_page("page_ai_assistant", OWNER)

    app.checkbox(key="agent_use_mock_llm").set_value(False).run()
    _button(app, "Run Agent").click().run()

    assert calls == []
    assert any("OPENAI_API_KEY is missing" in error.value for error in app.error)


def test_agent_failure_shows_the_error_title(monkeypatch):
    def broken(**kwargs):
        raise RuntimeError("tool crashed")

    monkeypatch.setattr(pv, "llm_config_problem", lambda: None)
    monkeypatch.setattr(pv, "run_react_workflow", broken)
    app = _run_page("page_ai_assistant", OWNER)

    _button(app, "Run Agent").click().run()

    assert any(error.value == "ReAct Loop failed." for error in app.error)
