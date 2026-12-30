"""F1 must-fix items: a backup that does not verify stops the upgrade; the backup folder is anchored
to the project root; the previous-runs view shows its empty and filled states."""

import hashlib
import sqlite3
from pathlib import Path

import pytest
from sqlalchemy import text
from streamlit.testing.v1 import AppTest

from src.db import database
from src.db.database import init_db, session_scope


def _file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_v2_file(url: str) -> None:
    init_db(url)
    with session_scope(url) as session:
        session.execute(text("DROP TABLE analysis_runs"))
        session.execute(text("UPDATE schema_version SET version = 2"))


def test_backup_mismatch_stops_the_upgrade_and_leaves_the_original_untouched(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'mismatch.db').as_posix()}"
    _make_v2_file(url)
    original_hash = _file_hash(tmp_path / "mismatch.db")
    counts = iter([{"applications": 1}, {"applications": 0}])
    monkeypatch.setattr(database, "_table_counts", lambda connection: next(counts))

    with pytest.raises(RuntimeError, match="Backup verification failed"):
        init_db(url)

    assert _file_hash(tmp_path / "mismatch.db") == original_hash
    connection = sqlite3.connect(tmp_path / "mismatch.db")
    try:
        assert connection.execute("SELECT version FROM schema_version").fetchone()[0] == 2
    finally:
        connection.close()


def test_backup_folder_is_anchored_to_the_project_root():
    project_root = Path(database.__file__).resolve().parents[2]

    assert database.DEFAULT_BACKUP_ROOT.is_absolute()
    assert database.DEFAULT_BACKUP_ROOT == project_root / "data" / "backups"


def _render_previous_runs(owner_email: str) -> None:
    from src.ui.analysis_runs_view import render_previous_runs
    render_previous_runs(owner_email)


def test_previous_runs_view_shows_the_empty_notice_when_there_are_no_runs(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBMATE_DB_URL", f"sqlite:///{(tmp_path / 'view.db').as_posix()}")

    app = AppTest.from_function(_render_previous_runs, args=("nobody@example.com",)).run()

    assert not app.exception
    assert any("No analysis runs yet" in element.value for element in app.info)
    assert len(app.get("dataframe")) == 0


def test_previous_runs_view_shows_a_table_when_runs_exist(tmp_path, monkeypatch):
    from src.services import analysis_history as history

    url = f"sqlite:///{(tmp_path / 'view_runs.db').as_posix()}"
    monkeypatch.setenv("JOBMATE_DB_URL", url)
    history.record_run("view@example.com", {
        "input_hash": "v" * 64, "status": "completed", "match_score": 64.0,
        "parsed_jd_json": "{}", "match_result_json": "{}", "match_report_md": "r",
        "options_json": "{}", "error": "",
    }, database_url=url)

    app = AppTest.from_function(_render_previous_runs, args=("view@example.com",)).run()

    assert not app.exception
    assert not any("No analysis runs yet" in element.value for element in app.info)
    assert len(app.get("dataframe")) == 1
