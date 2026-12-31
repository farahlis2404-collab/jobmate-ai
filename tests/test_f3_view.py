"""F3 page: opening it never calls the model; Generate calls once; accounts see only their own analyses."""

import copy
import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.services import analysis_history as history
from src.services.interview_prep import mock_generate
from src.services.profiles import save_profile
from src.tools.job_skill_breakdown import classify_job_skills

PROFILE = json.loads(Path("data/candidate_profile.example.json").read_text(encoding="utf-8"))
REQUIRED = ["Experience with Python and PyTorch.", "Strong communication and documentation skills."]
PREFERRED = ["Experience with OCR, document AI, or multimodal AI systems."]
ALICE = "alice@example.com"


@pytest.fixture
def database_url(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'view.db').as_posix()}"
    monkeypatch.setenv("JOBMATE_DB_URL", url)
    return url


@pytest.fixture
def model_calls(monkeypatch):
    """Replaces the page's model with a counting mock. Any call is recorded here."""
    calls: list[str] = []

    def counting_generate(prompt: str, prep_input: dict) -> str:
        calls.append(prompt)
        return mock_generate(prompt, prep_input)

    import src.ui.interview_prep_view as view
    monkeypatch.setattr(view, "build_generator", lambda: (counting_generate, "mock"))
    return calls


def _seed_analysis(owner: str, database_url: str) -> None:
    save_profile(owner, "Main Profile", copy.deepcopy(PROFILE), database_url=database_url)
    parsed = {"company": "Acme", "role": "Analyst", "required_skills": REQUIRED, "preferred_skills": PREFERRED}
    run = {
        "input_hash": "h" * 64, "status": "completed", "match_score": 60.0,
        "parsed_jd_json": json.dumps(parsed), "match_result_json": "{}", "match_report_md": "r",
        "options_json": "{}", "error": "",
        "skill_breakdown_json": json.dumps(classify_job_skills(REQUIRED, PREFERRED, PROFILE)),
    }
    history.record_run(owner, run, database_url=database_url)


def _render(owner_email: str) -> None:
    from src.ui.interview_prep_view import render_interview_prep
    render_interview_prep(owner_email)


def test_opening_the_page_makes_no_model_call(database_url, model_calls):
    _seed_analysis(ALICE, database_url)

    app = AppTest.from_function(_render, args=(ALICE,)).run()

    assert not app.exception
    assert model_calls == []
    assert any(button.label == "Generate" for button in app.button)


def test_generate_button_makes_one_call_and_shows_questions(database_url, model_calls):
    _seed_analysis(ALICE, database_url)
    app = AppTest.from_function(_render, args=(ALICE,)).run()

    app.button[0].click().run()

    assert not app.exception
    assert len(model_calls) == 1
    assert any("Draft" in element.value for element in app.markdown) or any(
        "Draft" in caption.value for caption in app.caption
    )


def test_second_visit_after_generate_makes_no_call(database_url, model_calls):
    _seed_analysis(ALICE, database_url)
    app = AppTest.from_function(_render, args=(ALICE,)).run()
    app.button[0].click().run()

    AppTest.from_function(_render, args=(ALICE,)).run()

    assert len(model_calls) == 1


def test_account_without_analyses_sees_empty_state_and_no_calls(database_url, model_calls):
    _seed_analysis(ALICE, database_url)

    app = AppTest.from_function(_render, args=("bob@example.com",)).run()

    assert not app.exception
    assert model_calls == []
    assert any("No analyses yet" in element.value for element in app.info)
    assert len(app.button) == 0


def test_model_output_is_shown_as_a_draft_with_sections_used(database_url, model_calls):
    _seed_analysis(ALICE, database_url)
    app = AppTest.from_function(_render, args=(ALICE,)).run()

    app.button[0].click().run()

    text = " ".join(element.value for element in list(app.caption) + list(app.markdown))
    assert "job requirements" in text
    assert "profile experience and projects" in text
