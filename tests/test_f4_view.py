"""F4 section: shows the checklist for one application; says so when there is nothing to show; no buttons, no model calls."""

import json

import pytest
from streamlit.testing.v1 import AppTest

from src.services import analysis_history as history

ALICE = "alice@example.com"
APP_ID = "acme-analyst-1"


@pytest.fixture
def database_url(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'f4view.db').as_posix()}"
    monkeypatch.setenv("JOBMATE_DB_URL", url)
    return url


def _application() -> dict:
    return {
        "id": APP_ID, "company": "Acme", "role": "Analyst", "status": "applied", "match_score": 60.0,
        "notes": [], "created_at": "2026-01-01 00:00:00", "updated_at": "2026-01-01 00:00:00",
    }


def _seed(database_url: str, breakdown: str | None) -> None:
    run = {
        "input_hash": "h" * 64, "status": "completed", "match_score": 60.0,
        "parsed_jd_json": '{"company": "Acme", "role": "Analyst"}', "match_result_json": "{}",
        "match_report_md": "r", "options_json": "{}", "error": "", "skill_breakdown_json": breakdown,
    }
    history.record_run(ALICE, run, application=_application(), database_url=database_url)


def _breakdown() -> str:
    return json.dumps({
        "matched": [{"skill": "Python", "kind": "required", "jd_evidence": "Python.", "profile_evidence": "skills.programming: Python"}],
        "partial": [{"skill": "Data Preprocessing", "kind": "required", "jd_evidence": "Design preprocessing pipelines.",
                     "profile_evidence": "projects[0] Paper Reproduction: provided a preprocessing workflow."}],
        "missing": [{"skill": "OCR", "kind": "preferred", "jd_evidence": "Experience with OCR.", "profile_evidence": None}],
        "unclassified": [],
    })


def _render(owner_email: str, app_id: str) -> None:
    from src.ui.resume_suggestions_view import render_resume_suggestions
    render_resume_suggestions(owner_email, app_id)


def _text(app: AppTest) -> str:
    return " ".join(element.value for element in list(app.markdown) + list(app.caption) + list(app.info))


def test_section_shows_covered_partial_and_gap_items(database_url):
    _seed(database_url, _breakdown())

    app = AppTest.from_function(_render, args=(ALICE, APP_ID)).run()

    assert not app.exception
    text = _text(app)
    assert "Resume suggestions" in text
    assert "Data Preprocessing" in text
    assert "projects[0] Paper Reproduction" in text
    assert "only if it is true" in text


def test_section_has_no_buttons_so_nothing_can_call_a_model(database_url):
    _seed(database_url, _breakdown())

    app = AppTest.from_function(_render, args=(ALICE, APP_ID)).run()

    assert len(app.button) == 0


def test_application_without_a_run_says_so(database_url):
    app = AppTest.from_function(_render, args=(ALICE, APP_ID)).run()

    assert any("No analysis is linked to this application yet" in element.value for element in app.info)


def test_run_from_before_f2b_says_so(database_url):
    _seed(database_url, None)

    app = AppTest.from_function(_render, args=(ALICE, APP_ID)).run()

    assert any("ran before F2b" in element.value for element in app.info)


def test_another_account_sees_no_suggestions(database_url):
    _seed(database_url, _breakdown())

    app = AppTest.from_function(_render, args=("bob@example.com", APP_ID)).run()

    assert not app.exception
    assert "Data Preprocessing" not in _text(app)
    assert any("No analysis is linked to this application yet" in element.value for element in app.info)
