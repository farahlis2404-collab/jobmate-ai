"""F4 lookup: the latest completed analysis linked to an application, owner-filtered, and nothing else."""

import json

import pytest

from src.services import analysis_history as history
from src.services.resume_tailoring import suggestions_for_application

ALICE = "alice@example.com"
BOB = "bob@example.com"
APP_ID = "acme-analyst-1"


@pytest.fixture
def database_url(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'f4.db').as_posix()}"
    monkeypatch.setenv("JOBMATE_DB_URL", url)
    return url


def _application(app_id: str = APP_ID) -> dict:
    return {
        "id": app_id, "company": "Acme", "role": "Analyst", "status": "applied", "match_score": 60.0,
        "notes": [], "created_at": "2026-01-01 00:00:00", "updated_at": "2026-01-01 00:00:00",
    }


def _breakdown(skill: str) -> str:
    return json.dumps({
        "matched": [{"skill": "Python", "kind": "required", "jd_evidence": "Python.", "profile_evidence": "skills.programming: Python"}],
        "partial": [],
        "missing": [{"skill": skill, "kind": "preferred", "jd_evidence": f"Experience with {skill}.", "profile_evidence": None}],
        "unclassified": [],
    })


def _run(breakdown: str | None, status: str = "completed") -> dict:
    return {
        "input_hash": "h" * 64, "status": status, "match_score": 60.0,
        "parsed_jd_json": '{"company": "Acme", "role": "Analyst"}', "match_result_json": "{}",
        "match_report_md": "r", "options_json": "{}", "error": "" if status == "completed" else "boom",
        "skill_breakdown_json": breakdown,
    }


def test_latest_completed_run_for_the_application_is_used(database_url):
    history.record_run(ALICE, _run(_breakdown("OCR")), application=_application(), database_url=database_url)
    history.record_run(ALICE, _run(_breakdown("Document AI")), application=_application(), database_url=database_url)

    result = suggestions_for_application(ALICE, APP_ID, database_url=database_url)

    assert result["status"] == "ok"
    assert [gap["skill"] for gap in result["suggestions"]["gaps"]] == ["Document AI"]


def test_failed_run_after_a_good_one_is_ignored(database_url):
    history.record_run(ALICE, _run(_breakdown("OCR")), application=_application(), database_url=database_url)
    history.record_run(ALICE, _run(None, status="failed"), application=_application(), database_url=database_url)

    result = suggestions_for_application(ALICE, APP_ID, database_url=database_url)

    assert result["status"] == "ok"
    assert [gap["skill"] for gap in result["suggestions"]["gaps"]] == ["OCR"]


def test_run_from_before_f2b_reports_no_breakdown(database_url):
    history.record_run(ALICE, _run(None), application=_application(), database_url=database_url)

    result = suggestions_for_application(ALICE, APP_ID, database_url=database_url)

    assert result == {"status": "no_breakdown", "suggestions": None}


def test_application_without_a_linked_run_reports_no_run(database_url):
    history.record_run(ALICE, _run(_breakdown("OCR")), application=None, database_url=database_url)

    result = suggestions_for_application(ALICE, APP_ID, database_url=database_url)

    assert result == {"status": "no_run", "suggestions": None}


def test_another_account_cannot_read_the_suggestions(database_url):
    history.record_run(ALICE, _run(_breakdown("OCR")), application=_application(), database_url=database_url)

    result = suggestions_for_application(BOB, APP_ID, database_url=database_url)

    assert result == {"status": "no_run", "suggestions": None}
