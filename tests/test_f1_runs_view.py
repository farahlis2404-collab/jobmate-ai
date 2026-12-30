"""F1: the previous-runs list shows the right columns and is wired into the Find Jobs call and History tab."""

from src.ui.analysis_runs_view import run_rows


def test_completed_run_row_shows_score_and_link_state():
    rows = run_rows([{"created_at": "2026-03-01 10:20:30", "status": "completed", "match_score": 72.4,
                      "application_id": 3, "error": ""}])

    assert rows == [{"When": "2026-03-01 10:20", "Status": "completed", "Match": "72%",
                     "Saved to application": "yes", "Error": ""}]


def test_failed_run_row_shows_error_and_no_score():
    rows = run_rows([{"created_at": "2026-03-01 10:20:30", "status": "failed", "match_score": None,
                      "application_id": None, "error": "FileNotFoundError: missing"}])

    assert rows[0]["Match"] == ""
    assert rows[0]["Saved to application"] == "no"
    assert rows[0]["Error"] == "FileNotFoundError: missing"


def test_empty_history_gives_no_rows():
    assert run_rows([]) == []


def test_find_jobs_call_passes_the_signed_in_owner():
    import inspect
    from src.ui import page_views

    source = inspect.getsource(page_views)
    assert "owner_email=current_owner()" in source
    assert "render_previous_runs(current_owner())" in source
