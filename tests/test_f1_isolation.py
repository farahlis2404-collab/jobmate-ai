"""F1 red tests: one account never sees or links another account's analysis runs."""

import pytest

from src.db.database import session_scope
from src.db.repositories import ApplicationRepository, UserRepository
from src.services import analysis_history as history


@pytest.fixture
def database_url(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'isolation.db').as_posix()}"
    monkeypatch.setenv("JOBMATE_DB_URL", url)
    return url


def _run(**overrides) -> dict:
    return {"input_hash": "a" * 64, "status": "completed", "match_score": 50.0,
            "parsed_jd_json": "{}", "match_result_json": "{}", "match_report_md": "r",
            "options_json": "{}", "error": "", **overrides}


def test_other_account_cannot_list_runs(database_url):
    history.record_run("alice@example.com", _run(match_report_md="alice-only"), database_url=database_url)

    assert history.runs_for("bob@example.com", database_url=database_url) == []


def test_other_account_cannot_find_a_completed_run_by_hash(database_url):
    history.record_run("alice@example.com", _run(), database_url=database_url)

    assert history.find_completed_run("bob@example.com", "a" * 64, database_url=database_url) is None


def test_run_cannot_link_to_another_accounts_application(database_url):
    history.record_run("alice@example.com", _run(), application={
        "id": "shared-id", "company": "Acme", "role": "Analyst", "status": "applied",
        "notes": [], "created_at": "2026-01-01 00:00:00", "updated_at": "2026-01-01 00:00:00",
    }, database_url=database_url)

    history.record_run("bob@example.com", _run(), application=None,
                       run_application_key="shared-id", database_url=database_url)

    bob_runs = history.runs_for("bob@example.com", database_url=database_url)
    assert bob_runs[0]["application_id"] is None
    with session_scope(database_url) as session:
        bob = UserRepository(session).get_by_email("bob@example.com")
        assert ApplicationRepository(session).list_records(bob.id) == []
