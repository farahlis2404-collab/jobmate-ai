"""F1 review fixes (items 1-5): re-run preservation, legacy files without a version row,
email normalisation, recording-failure handling, and the backup folder being git-ignored."""

import sqlite3
from pathlib import Path

import pytest

from src.db import database
from src.db.database import init_db, schema_version, session_scope
from src.db.repositories import ApplicationRepository, UserRepository
from src.services import analysis_history as history
from src.workflows import job_analysis_workflow as workflow
from src.workflows.job_analysis_workflow import run_job_analysis

SAMPLE_JD = "data/sample_jd.txt"
SAMPLE_PROFILE = "data/candidate_profile.example.json"


def _run(**overrides) -> dict:
    return {"input_hash": "c" * 64, "status": "completed", "match_score": 50.0,
            "parsed_jd_json": "{}", "match_result_json": "{}", "match_report_md": "r",
            "options_json": "{}", "error": "", **overrides}


def _stored(database_url: str, email: str) -> dict:
    with session_scope(database_url) as session:
        owner = UserRepository(session).get_by_email(email)
        return ApplicationRepository(session).list_records(owner.id)[0]


@pytest.fixture
def database_url(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'fixes.db').as_posix()}"
    monkeypatch.setenv("JOBMATE_DB_URL", url)
    return url


# Item 1: a re-run keeps what the legacy tracker kept
def test_rerun_keeps_company_role_created_at_and_imported_extra_fields(database_url):
    original = {"id": "acme-analyst-1", "company": "Acme", "role": "Analyst", "status": "applied",
                "notes": ["first"], "created_at": "2026-01-01 00:00:00",
                "updated_at": "2026-01-01 00:00:00", "imported_extra": "keep me"}
    history.record_run("alice@example.com", _run(), application=original, database_url=database_url)
    rerun = {"id": "acme-analyst-1", "company": "Acme Corp", "role": "Senior Analyst", "status": "interested",
             "notes": ["second"], "created_at": "2026-03-03 09:00:00",
             "updated_at": "2026-03-03 09:00:00", "match_score": 81.0}

    history.record_run("alice@example.com", _run(match_score=81.0), application=rerun,
                       database_url=database_url)

    stored = _stored(database_url, "alice@example.com")
    assert stored["company"] == "Acme"
    assert stored["role"] == "Analyst"
    assert stored["created_at"] == "2026-01-01 00:00:00"
    assert stored["imported_extra"] == "keep me"
    assert stored["status"] == "applied"
    assert stored["notes"] == ["first", "second"]
    assert stored["match_score"] == 81.0
    assert stored["updated_at"] == "2026-03-03 09:00:00"


# Item 2: a file with tables but no version row is treated as schema 1 and migrated
def test_legacy_file_without_version_row_is_migrated_not_stamped(tmp_path):
    path = tmp_path / "no_version.db"
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL,
                            password_hash TEXT, salt TEXT, created_at TEXT);
        CREATE TABLE jobs (id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL,
                           company TEXT NOT NULL, role TEXT NOT NULL,
                           source_url TEXT, jd_text TEXT, created_at TEXT);
        CREATE TABLE applications (id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL,
                                   app_id TEXT NOT NULL, status TEXT NOT NULL);
        INSERT INTO users (id, email) VALUES (1, 'legacy@example.com');
        INSERT INTO applications (owner_id, app_id, status) VALUES (1, 'a-1', 'interview');
        """
    )
    connection.commit()
    connection.close()
    url = f"sqlite:///{path.as_posix()}"

    report = init_db(url)

    assert report["migrated_from"] == 1
    assert schema_version(url) == 3
    connection = sqlite3.connect(path)
    statuses = dict(connection.execute("SELECT app_id, status FROM applications"))
    job_columns = {row[1] for row in connection.execute("PRAGMA table_info(jobs)")}
    connection.close()
    assert statuses == {"a-1": "interviewing"}
    assert "job_key" in job_columns


# Item 4: owner email is normalised on write, as on read
def test_mixed_case_owner_email_is_stored_and_found(database_url):
    history.record_run("Mixed@Example.com ", _run(), database_url=database_url)

    assert len(history.runs_for("mixed@example.com", database_url=database_url)) == 1
    assert history.find_completed_run("MIXED@example.com", "c" * 64, database_url=database_url) is not None


# Item 5: failures in recording are logged, and never hide the analysis error
def test_completed_run_that_cannot_be_recorded_is_logged_and_raised(tmp_path, database_url, monkeypatch, caplog):
    def broken_record_run(*args, **kwargs):
        raise RuntimeError("database unavailable")
    monkeypatch.setattr(workflow, "record_run", broken_record_run)

    with pytest.raises(RuntimeError, match="database unavailable"):
        run_job_analysis(jd_path=SAMPLE_JD, profile_path=SAMPLE_PROFILE, output_dir=str(tmp_path / "out"),
                         verbose=False, owner_email="alice@example.com")

    assert "could not be recorded" in caplog.text


def test_failed_run_that_cannot_be_recorded_keeps_the_original_error(tmp_path, database_url, monkeypatch, caplog):
    def broken_record_run(*args, **kwargs):
        raise RuntimeError("database unavailable")
    monkeypatch.setattr(workflow, "record_run", broken_record_run)

    with pytest.raises(FileNotFoundError):
        run_job_analysis(jd_path=str(tmp_path / "missing.txt"), profile_path=SAMPLE_PROFILE,
                         output_dir=str(tmp_path / "out"), verbose=False, owner_email="alice@example.com")

    assert "could not be recorded" in caplog.text


# Item 3: backups are never committed
def test_backup_folder_is_git_ignored():
    lines = Path(".gitignore").read_text(encoding="utf-8").splitlines()

    assert "data/backups/" in lines
