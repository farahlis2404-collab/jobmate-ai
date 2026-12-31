"""F2b page: a job selector for the signed-in account's analyses, with the three lists and their evidence."""

import json

import pytest
from streamlit.testing.v1 import AppTest

from src.services import analysis_history as history
from src.ui.job_skills_view import breakdown_rows, parse_breakdown


@pytest.fixture
def database_url(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'view.db').as_posix()}"
    monkeypatch.setenv("JOBMATE_DB_URL", url)
    return url


def _breakdown() -> str:
    return json.dumps({
        "matched": [{"skill": "Python", "kind": "required", "jd_evidence": "Experience with Python.",
                     "profile_evidence": "skills.programming: Python"}],
        "partial": [{"skill": "Data Preprocessing", "kind": "required", "jd_evidence": "Design preprocessing pipelines.",
                     "profile_evidence": "projects[0] Paper Reproduction: provided a preprocessing workflow."}],
        "missing": [{"skill": "OCR", "kind": "preferred", "jd_evidence": "Experience with OCR.",
                     "profile_evidence": None}],
        "unclassified": [{"sentence": "Strong communication skills."}],
    })


def _run(company: str, breakdown: str | None) -> dict:
    return {"input_hash": company.ljust(64, "x")[:64], "status": "completed", "match_score": 60.0,
            "parsed_jd_json": json.dumps({"company": company, "role": "Analyst"}),
            "match_result_json": "{}", "match_report_md": "r", "options_json": "{}", "error": "",
            "skill_breakdown_json": breakdown}


def test_breakdown_rows_show_the_jd_and_profile_evidence():
    parsed = parse_breakdown(_breakdown())

    assert breakdown_rows(parsed["matched"]) == [{
        "Skill": "Python", "Missing as": "required", "Evidence in the job post": "Experience with Python.",
        "Evidence in your profile": "skills.programming: Python",
    }]
    assert breakdown_rows(parsed["missing"])[0]["Evidence in your profile"] == "None found"


def _render_job_breakdown(owner_email: str) -> None:
    from src.ui.job_skills_view import render_job_breakdown
    render_job_breakdown(owner_email)


def test_page_lists_each_job_with_its_three_lists(database_url):
    history.record_run("alice@example.com", _run("Acme", _breakdown()), database_url=database_url)

    app = AppTest.from_function(_render_job_breakdown, args=("alice@example.com",)).run()

    assert not app.exception
    assert len(app.selectbox) == 1
    assert any("Acme - Analyst" in caption.value for caption in app.caption)
    assert len(app.get("dataframe")) == 3


def test_page_says_when_a_run_has_no_breakdown(database_url):
    history.record_run("alice@example.com", _run("Old Co", None), database_url=database_url)

    app = AppTest.from_function(_render_job_breakdown, args=("alice@example.com",)).run()

    assert any("ran before F2b" in element.value for element in app.info)
    assert len(app.get("dataframe")) == 0


def test_new_account_sees_no_jobs_and_no_other_accounts_jobs(database_url):
    history.record_run("alice@example.com", _run("Acme", _breakdown()), database_url=database_url)

    app = AppTest.from_function(_render_job_breakdown, args=("bob@example.com",)).run()

    assert not app.exception
    assert len(app.selectbox) == 0
    assert any("No analyses yet" in element.value for element in app.info)
