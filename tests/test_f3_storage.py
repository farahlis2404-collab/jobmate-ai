"""F3 storage: schema 5 adds one table; upgrades need explicit approval; a failed upgrade leaves the data as it was."""

import hashlib
import sqlite3
from pathlib import Path

import pytest
from sqlalchemy import text

from src.db import database
from src.db.database import (
    ALLOW_MIGRATION_ENV,
    SCHEMA_VERSION,
    MigrationNotApproved,
    dispose_engines,
    init_db,
    schema_version,
    session_scope,
)


def _snapshot(path: Path) -> dict:
    connection = sqlite3.connect(path)
    try:
        tables = [row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        counts = {t: connection.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0] for t in tables}
        apps = connection.execute("SELECT * FROM applications ORDER BY id").fetchall()
        runs = connection.execute("SELECT * FROM analysis_runs ORDER BY id").fetchall() if "analysis_runs" in tables else []
        return {"tables": tables, "counts": counts, "apps": apps, "runs": runs}
    finally:
        connection.close()


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_schema_4_file(path: Path, monkeypatch) -> None:
    """A file shaped like the released schema 4: current tables, no interview_prep, version 4, one run and one application."""
    url = f"sqlite:///{path.as_posix()}"
    monkeypatch.setenv(ALLOW_MIGRATION_ENV, "1")
    init_db(url)
    with session_scope(url) as session:
        session.execute(text("DROP TABLE IF EXISTS interview_prep"))
        session.execute(text("UPDATE schema_version SET version = 4"))
        session.execute(text(
            "INSERT INTO users (email, password_hash, created_at) VALUES ('owner@example.com', 'x', '2026-01-01')"
        ))
        session.execute(text(
            "INSERT INTO analysis_runs (owner_id, input_hash, status, match_score, parsed_jd_json, match_result_json, "
            "match_report_md, options_json, error, created_at, skill_breakdown_json) "
            "VALUES (1, 'h', 'completed', 50.0, '{}', '{}', 'r', '{}', '', '2026-01-01', NULL)"
        ))
    dispose_engines()


def test_schema_version_is_5():
    assert SCHEMA_VERSION == 5


def test_fresh_database_has_the_interview_prep_table(tmp_path, monkeypatch):
    monkeypatch.delenv(ALLOW_MIGRATION_ENV, raising=False)
    path = tmp_path / "fresh.db"
    init_db(f"sqlite:///{path.as_posix()}")

    assert "interview_prep" in _snapshot(path)["tables"]
    assert schema_version(f"sqlite:///{path.as_posix()}") == 5


def test_upgrade_is_refused_without_approval_and_the_file_is_untouched(tmp_path, monkeypatch):
    path = tmp_path / "old.db"
    _make_schema_4_file(path, monkeypatch)
    before = _sha(path)
    backups = tmp_path / "backups"
    monkeypatch.setattr(database, "BACKUP_ROOT", backups)
    monkeypatch.delenv(ALLOW_MIGRATION_ENV, raising=False)

    with pytest.raises(MigrationNotApproved):
        init_db(f"sqlite:///{path.as_posix()}")

    assert _sha(path) == before
    assert not backups.exists() or not any(backups.iterdir())


def test_approved_upgrade_keeps_existing_rows_and_adds_the_table(tmp_path, monkeypatch):
    path = tmp_path / "old.db"
    _make_schema_4_file(path, monkeypatch)
    before = _snapshot(path)
    monkeypatch.setattr(database, "BACKUP_ROOT", tmp_path / "backups")
    monkeypatch.setenv(ALLOW_MIGRATION_ENV, "1")

    report = init_db(f"sqlite:///{path.as_posix()}")
    dispose_engines()
    after = _snapshot(path)

    assert report["migrated_from"] == 4
    assert schema_version(f"sqlite:///{path.as_posix()}") == 5
    assert "interview_prep" in after["tables"]
    assert after["apps"] == before["apps"]
    assert after["runs"] == before["runs"]
    assert {t: c for t, c in after["counts"].items() if t != "interview_prep"} == before["counts"]


def test_failed_upgrade_leaves_the_version_and_rows_unchanged(tmp_path, monkeypatch):
    path = tmp_path / "old.db"
    _make_schema_4_file(path, monkeypatch)
    before = _snapshot(path)
    monkeypatch.setattr(database, "BACKUP_ROOT", tmp_path / "backups")
    monkeypatch.setenv(ALLOW_MIGRATION_ENV, "1")

    def broken_step(session):
        raise RuntimeError("simulated failure")

    monkeypatch.setitem(database.MIGRATIONS, 5, broken_step)
    with pytest.raises(RuntimeError):
        init_db(f"sqlite:///{path.as_posix()}")
    dispose_engines()

    after = _snapshot(path)
    connection = sqlite3.connect(path)
    try:
        assert connection.execute("SELECT version FROM schema_version").fetchone()[0] == 4
    finally:
        connection.close()
    assert after["apps"] == before["apps"]
    assert after["runs"] == before["runs"]
    backups = list((tmp_path / "backups").glob("old-pre-v5-*.db"))
    assert len(backups) == 1, "the verified backup must exist for a manual rollback"


def test_interview_prep_rows_are_removed_with_their_run(tmp_path, monkeypatch):
    path = tmp_path / "cascade.db"
    url = f"sqlite:///{path.as_posix()}"
    monkeypatch.delenv(ALLOW_MIGRATION_ENV, raising=False)
    init_db(url)
    with session_scope(url) as session:
        session.execute(text("INSERT INTO users (email, password_hash, created_at) VALUES ('o@example.com','x','2026-01-01')"))
        session.execute(text(
            "INSERT INTO analysis_runs (owner_id, input_hash, status, match_score, parsed_jd_json, match_result_json, "
            "match_report_md, options_json, error, created_at) "
            "VALUES (1,'h','completed',1.0,'{}','{}','r','{}','','2026-01-01')"
        ))
        session.execute(text(
            "INSERT INTO interview_prep (owner_id, analysis_run_id, prompt_version, prompt_hash, model, content_json, created_at) "
            "VALUES (1, 1, 'f3-v1', 'p', 'mock', '{}', '2026-01-01')"
        ))
    with session_scope(url) as session:
        session.execute(text("DELETE FROM analysis_runs"))
    with session_scope(url) as session:
        assert session.execute(text("SELECT count(*) FROM interview_prep")).scalar() == 0
    dispose_engines()
