"""F1 fixes: stored error text is short and free of absolute paths; the runs table column is labelled as a link."""

import pytest

from src.db.database import session_scope
from src.db.repositories import AnalysisRunRepository, UserRepository
from src.workflows import job_analysis_workflow as workflow
from src.workflows.job_analysis_workflow import error_summary, run_job_analysis

SAMPLE_PROFILE = "data/candidate_profile.example.json"


@pytest.fixture
def database_url(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'error.db').as_posix()}"
    monkeypatch.setenv("JOBMATE_DB_URL", url)
    return url


def test_error_summary_keeps_short_messages_unchanged():
    assert error_summary(ValueError("bad input")) == "ValueError: bad input"


def test_error_summary_replaces_windows_and_posix_paths():
    text = error_summary(FileNotFoundError(r"C:\Users\someone\jobs\post.txt and /home/someone/x.json missing"))

    assert "C:\\Users" not in text
    assert "/home/someone" not in text
    assert "<path>" in text


def test_error_summary_is_capped_in_length():
    text = error_summary(RuntimeError("x" * 2000))

    assert len(text) <= workflow.MAX_ERROR_LENGTH


def test_stored_failed_run_error_has_no_path_and_is_capped(tmp_path, database_url, monkeypatch):
    def failing_load(path):
        raise OSError(r"cannot read C:\private\folder\jd.txt " + "y" * 1000)
    monkeypatch.setattr(workflow, "load_text", failing_load)

    with pytest.raises(OSError):
        run_job_analysis(jd_path="data/sample_jd.txt", profile_path=SAMPLE_PROFILE,
                         output_dir=str(tmp_path / "out"), verbose=False, owner_email="alice@example.com")

    with session_scope(database_url) as session:
        owner = UserRepository(session).get_by_email("alice@example.com")
        stored = AnalysisRunRepository(session).list_for_owner(owner.id)[0]["error"]
    assert "C:\\private" not in stored
    assert len(stored) <= workflow.MAX_ERROR_LENGTH


def test_runs_table_column_says_linked_to_tracked_application():
    from src.ui.analysis_runs_view import run_rows

    row = run_rows([{"created_at": "2026-03-01 10:20:30", "status": "completed", "match_score": 70.0,
                     "application_id": 1, "error": ""}])[0]

    assert row["Linked to tracked application"] == "yes"
    assert "Saved to application" not in row
