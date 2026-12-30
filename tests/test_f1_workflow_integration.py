"""F1 red tests: run_job_analysis records runs for an owner; without an owner nothing is stored."""

import json

import pytest

from src.db.database import session_scope
from src.db.repositories import ApplicationRepository, UserRepository
from src.services import analysis_history as history
from src.workflows.job_analysis_workflow import run_job_analysis

SAMPLE_JD = "data/sample_jd.txt"
SAMPLE_PROFILE = "data/candidate_profile.example.json"


@pytest.fixture
def database_url(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'workflow.db').as_posix()}"
    monkeypatch.setenv("JOBMATE_DB_URL", url)
    return url


def _run(tmp_path, **overrides):
    options = {
        "jd_path": SAMPLE_JD,
        "profile_path": SAMPLE_PROFILE,
        "output_dir": str(tmp_path / "out"),
        "use_mock_llm": True,
        "verbose": False,
        **overrides,
    }
    return run_job_analysis(**options)


def test_without_owner_no_run_is_stored(tmp_path, database_url):
    _run(tmp_path)

    with session_scope(database_url) as session:
        assert UserRepository(session).get_by_email("alice@example.com") is None


def test_owner_run_is_recorded_as_completed(tmp_path, database_url):
    result = _run(tmp_path, owner_email="alice@example.com")

    runs = history.runs_for("alice@example.com", database_url=database_url)
    assert len(runs) == 1
    assert runs[0]["status"] == "completed"
    assert runs[0]["match_report_md"]
    assert json.loads(runs[0]["parsed_jd_json"])["company"]
    assert runs[0]["match_score"] == result["match_result"].match_score


def test_owner_run_without_save_flag_does_not_track_application(tmp_path, database_url):
    _run(tmp_path, owner_email="alice@example.com", save_application=False)

    with session_scope(database_url) as session:
        owner = UserRepository(session).get_by_email("alice@example.com")
        assert ApplicationRepository(session).list_records(owner.id) == []


def test_owner_run_with_save_flag_tracks_application_in_database(tmp_path, database_url):
    result = _run(tmp_path, owner_email="alice@example.com", save_application=True)

    with session_scope(database_url) as session:
        owner = UserRepository(session).get_by_email("alice@example.com")
        records = ApplicationRepository(session).list_records(owner.id)
    assert [record["id"] for record in records] == [result["application_id"]]
    assert records[0]["status"] == "interested"
    runs = history.runs_for("alice@example.com", database_url=database_url)
    assert runs[0]["application_id"] is not None


def test_failed_analysis_is_recorded_and_error_re_raised(tmp_path, database_url):
    with pytest.raises(FileNotFoundError):
        _run(tmp_path, owner_email="alice@example.com", jd_path=str(tmp_path / "missing.txt"))

    runs = history.runs_for("alice@example.com", database_url=database_url)
    assert runs[0]["status"] == "failed"
    assert runs[0]["error"]
