"""F1 red tests: recording analysis runs through the history service."""

import pytest

from src.db.database import session_scope
from src.db.models import ApplicationEvent
from src.db.repositories import ApplicationRepository, UserRepository
from src.services import analysis_history as history


@pytest.fixture
def database_url(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'runs.db').as_posix()}"
    monkeypatch.setenv("JOBMATE_DB_URL", url)
    return url


def _run(**overrides) -> dict:
    return {
        "input_hash": "h" * 64,
        "status": "completed",
        "match_score": 72.5,
        "parsed_jd_json": '{"company": "Acme"}',
        "match_result_json": '{"match_score": 72.5}',
        "match_report_md": "# Report",
        "options_json": '{"use_llm_matcher": false}',
        "error": "",
        **overrides,
    }


def _application(app_id: str = "acme-analyst-1", status: str = "applied") -> dict:
    return {
        "id": app_id,
        "company": "Acme",
        "role": "Analyst",
        "status": status,
        "match_score": 60.0,
        "notes": ["first note"],
        "created_at": "2026-01-01 00:00:00",
        "updated_at": "2026-01-01 00:00:00",
    }


def test_completed_run_is_stored_and_listed_for_its_owner(database_url):
    history.record_run("alice@example.com", _run(), database_url=database_url)

    runs = history.runs_for("alice@example.com", database_url=database_url)

    assert len(runs) == 1
    assert runs[0]["status"] == "completed"
    assert runs[0]["match_score"] == 72.5
    assert runs[0]["match_report_md"] == "# Report"
    assert runs[0]["application_id"] is None


def test_failed_run_is_stored_with_its_error(database_url):
    history.record_run("alice@example.com", _run(status="failed", match_score=None, error="JD missing"),
                       database_url=database_url)

    runs = history.runs_for("alice@example.com", database_url=database_url)

    assert runs[0]["status"] == "failed"
    assert runs[0]["error"] == "JD missing"


def test_run_without_tracking_creates_no_application(database_url):
    history.record_run("alice@example.com", _run(), application=None, database_url=database_url)

    with session_scope(database_url) as session:
        owner = UserRepository(session).get_by_email("alice@example.com")
        assert ApplicationRepository(session).list_records(owner.id) == []


def test_run_is_linked_to_existing_application_without_changing_its_status(database_url):
    history.record_run("alice@example.com", _run(), application=_application(), database_url=database_url)

    history.record_run("alice@example.com", _run(match_score=80.0, status="completed"),
                       application=None, run_application_key="acme-analyst-1",
                       database_url=database_url)

    runs = history.runs_for("alice@example.com", database_url=database_url)
    assert all(run["application_id"] is not None for run in runs)
    with session_scope(database_url) as session:
        owner = UserRepository(session).get_by_email("alice@example.com")
        record = ApplicationRepository(session).list_records(owner.id)[0]
    assert record["status"] == "applied"


def test_recording_a_run_writes_one_analysis_event_and_keeps_status(database_url):
    history.record_run("alice@example.com", _run(), application=_application(), database_url=database_url)

    with session_scope(database_url) as session:
        events = [event.event_type for event in session.query(ApplicationEvent).order_by(ApplicationEvent.id)]
    assert events.count("analysis_run") == 1
    assert "status_changed" not in events


def test_rerun_keeps_status_and_notes_of_existing_application(database_url):
    history.record_run("alice@example.com", _run(), application=_application(), database_url=database_url)
    rerun_record = {**_application(status="interested"), "notes": ["second note"], "match_score": 81.0}

    history.record_run("alice@example.com", _run(match_score=81.0), application=rerun_record,
                       database_url=database_url)

    with session_scope(database_url) as session:
        owner = UserRepository(session).get_by_email("alice@example.com")
        record = ApplicationRepository(session).list_records(owner.id)[0]
    assert record["status"] == "applied"
    assert record["notes"] == ["first note", "second note"]
    assert record["match_score"] == 81.0


def test_same_input_hash_finds_latest_completed_run(database_url):
    history.record_run("alice@example.com", _run(match_score=70.0), database_url=database_url)
    history.record_run("alice@example.com", _run(status="failed", error="x"), database_url=database_url)

    found = history.find_completed_run("alice@example.com", "h" * 64, database_url=database_url)

    assert found is not None
    assert found["match_score"] == 70.0


def test_unknown_hash_finds_nothing(database_url):
    assert history.find_completed_run("alice@example.com", "z" * 64, database_url=database_url) is None
