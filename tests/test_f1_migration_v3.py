"""F1 red tests: schema v3 (analysis_runs table), pre-migration backup, and refusal of newer schemas."""

import sqlite3

import pytest
from sqlalchemy import inspect, text

from src.db import database
from src.db.database import SCHEMA_VERSION, get_engine, init_db, schema_version, session_scope
from src.db.models import Application, User


def _db_path(url: str) -> str:
    return url.removeprefix("sqlite:///")


@pytest.fixture
def backup_root(tmp_path, monkeypatch):
    root = tmp_path / "backups"
    monkeypatch.setattr(database, "BACKUP_ROOT", root)
    return root


def _make_v2_database(url: str) -> None:
    """Build a current-shape database and turn it into a schema-2 file: no analysis_runs, version 2."""
    init_db(url)
    with session_scope(url) as session:
        session.execute(text("DROP TABLE analysis_runs"))
        session.execute(text("UPDATE schema_version SET version = 2"))


def test_schema_version_is_3():
    assert SCHEMA_VERSION == 3


def test_fresh_database_gets_analysis_runs_table(isolated_url):
    init_db(isolated_url)

    assert "analysis_runs" in inspect(get_engine(isolated_url)).get_table_names()
    assert schema_version(isolated_url) == 3


def test_upgrade_from_v2_adds_table_and_keeps_existing_rows(isolated_url, backup_root):
    _make_v2_database(isolated_url)
    with session_scope(isolated_url) as session:
        user = User(email="keep@example.com")
        session.add(user)
        session.flush()
        session.add(Application(
            owner_id=user.id, app_id="acme-analyst-1", company="Acme", role="Analyst",
            status="interested", created_at="2026-01-01 00:00:00", updated_at="2026-01-01 00:00:00",
        ))

    report = init_db(isolated_url)

    assert report["migrated_from"] == 2
    assert schema_version(isolated_url) == 3
    with session_scope(isolated_url) as session:
        assert session.query(Application).count() == 1


def test_upgrade_takes_a_verified_backup_before_changing_the_file(isolated_url, backup_root):
    _make_v2_database(isolated_url)

    init_db(isolated_url)

    backups = list(backup_root.glob("*.db"))
    assert len(backups) == 1
    connection = sqlite3.connect(backups[0])
    try:
        version = connection.execute("SELECT version FROM schema_version").fetchone()[0]
        has_runs_table = connection.execute(
            "SELECT count(*) FROM sqlite_master WHERE name = 'analysis_runs'"
        ).fetchone()[0]
    finally:
        connection.close()
    assert version == 2
    assert has_runs_table == 0


def test_fresh_database_creates_no_backup(isolated_url, backup_root):
    init_db(isolated_url)

    assert not backup_root.exists() or not list(backup_root.glob("*.db"))


def test_newer_schema_is_refused(isolated_url, backup_root):
    init_db(isolated_url)
    with session_scope(isolated_url) as session:
        session.execute(text("UPDATE schema_version SET version = 99"))

    with pytest.raises(RuntimeError, match="newer"):
        init_db(isolated_url)


@pytest.fixture
def isolated_url(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'v3.db').as_posix()}"
    monkeypatch.setenv("JOBMATE_DB_URL", url)
    database.dispose_engines()
    yield url
    database.dispose_engines()
