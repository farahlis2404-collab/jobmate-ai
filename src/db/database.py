"""Database connection, sessions and schema setup for JobMate (SQLite for now, PostgreSQL later).

The database URL comes from JOBMATE_DB_URL. The default is data/jobmate.db, which DBeaver can open
directly. Tests point the variable at a temporary file.
"""

import os
import sqlite3
from collections.abc import Iterator
from datetime import datetime
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, delete, event, select, text, update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from src.db.models import Application, Base, SchemaVersion
from src.tools.application_status import LEGACY_STATUS_MAP

DATABASE_URL_ENV = "JOBMATE_DB_URL"
DEFAULT_DATABASE_URL = "sqlite:///data/jobmate.db"
SCHEMA_VERSION = 5
# A file that has tables but no version row predates the version table: treat it as schema 1.
LEGACY_VERSION = 1
# Anchored to the project folder, so a run from another working directory still backs up into the project.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BACKUP_ROOT = PROJECT_ROOT / "data" / "backups"
BACKUP_ROOT = DEFAULT_BACKUP_ROOT


def database_url() -> str:
    return os.getenv(DATABASE_URL_ENV) or DEFAULT_DATABASE_URL


def _ensure_sqlite_folder(url: str) -> None:
    prefix = "sqlite:///"
    if url.startswith(prefix) and not url.startswith(prefix + ":memory:"):
        Path(url[len(prefix):]).parent.mkdir(parents=True, exist_ok=True)


_engines: dict[str, Engine] = {}


def _create_engine(url: str) -> Engine:
    _ensure_sqlite_folder(url)
    engine = create_engine(url, connect_args={"check_same_thread": False})
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _enable_foreign_keys(dbapi_connection, _record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    return engine


def get_engine(url: str | None = None) -> Engine:
    resolved = url or database_url()
    if resolved not in _engines:
        _engines[resolved] = _create_engine(resolved)
    return _engines[resolved]


def dispose_engines() -> None:
    """Close every pooled connection and forget the schema-initialised URLs (used by tests)."""
    for engine in _engines.values():
        engine.dispose()
    _engines.clear()
    _initialised_urls.clear()


def session_factory(url: str | None = None) -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(url), expire_on_commit=False)


@contextmanager
def _raw_session(url: str | None = None) -> Iterator[Session]:
    session = session_factory(url)()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


_initialised_urls: set[str] = set()


@contextmanager
def session_scope(url: str | None = None) -> Iterator[Session]:
    """A session that commits on success and rolls back on any error.

    The schema is created the first time a URL is used in this process.
    """
    resolved = url or database_url()
    if resolved not in _initialised_urls:
        init_db(resolved)
    with _raw_session(resolved) as session:
        yield session


def _upgrade_to_v2(session: Session) -> dict:
    """Schema 2: canonical application statuses, and a per-account key for saved job postings."""
    status_updates = {}
    for legacy, canonical in LEGACY_STATUS_MAP.items():
        result = session.execute(
            update(Application).where(Application.status == legacy).values(status=canonical)
        )
        status_updates[f"{legacy} -> {canonical}"] = result.rowcount

    columns = {row[1] for row in session.execute(text("PRAGMA table_info(jobs)"))}
    if "job_key" not in columns:
        session.execute(text("ALTER TABLE jobs ADD COLUMN job_key VARCHAR(64)"))
        session.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_job_owner_key ON jobs (owner_id, job_key)"
        ))
    return {"status_updates": status_updates}


def _upgrade_to_v3(session: Session) -> dict:
    """Schema 3: analysis_runs. The table is created by create_all; nothing else changes."""
    return {"analysis_runs_table": "analysis_runs" in {
        row[0] for row in session.execute(text("SELECT name FROM sqlite_master WHERE type = 'table'"))
    }}


def _upgrade_to_v4(session: Session) -> dict:
    """Schema 4: a nullable skill_breakdown_json column on analysis_runs. Existing rows keep NULL."""
    columns = {row[1] for row in session.execute(text("PRAGMA table_info(analysis_runs)"))}
    if "skill_breakdown_json" not in columns:
        session.execute(text("ALTER TABLE analysis_runs ADD COLUMN skill_breakdown_json TEXT"))
    return {"skill_breakdown_column_added": "skill_breakdown_json" not in columns}


def _upgrade_to_v5(session: Session) -> dict:
    """Schema 5: the interview_prep table. create_all creates the table before the steps run; no rows are copied."""
    return {"interview_prep_table": "created by create_all"}


MIGRATIONS = {2: _upgrade_to_v2, 3: _upgrade_to_v3, 4: _upgrade_to_v4, 5: _upgrade_to_v5}


def _sqlite_file(resolved: str) -> Path | None:
    prefix = "sqlite:///"
    if not resolved.startswith(prefix) or resolved.startswith(prefix + ":memory:"):
        return None
    path = Path(resolved[len(prefix):])
    return path if path.is_file() and path.stat().st_size > 0 else None


def _stored_version(connection: sqlite3.Connection) -> int | None:
    has_table = connection.execute(
        "SELECT count(*) FROM sqlite_master WHERE type = 'table' AND name = 'schema_version'"
    ).fetchone()[0]
    if not has_table:
        return None
    row = connection.execute("SELECT version FROM schema_version").fetchone()
    return None if row is None else row[0]


def _has_existing_tables(resolved: str) -> bool:
    path = _sqlite_file(resolved)
    if path is None:
        return False
    connection = sqlite3.connect(path)
    try:
        return connection.execute("SELECT count(*) FROM sqlite_master WHERE type = 'table'").fetchone()[0] > 0
    finally:
        connection.close()


def _table_counts(connection: sqlite3.Connection) -> dict[str, int]:
    names = [row[0] for row in connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
    )]
    return {name: connection.execute(f"SELECT count(*) FROM {_quoted_identifier(name)}").fetchone()[0]
            for name in names}


def _quoted_identifier(name: str) -> str:
    """A table name safe to put in SQL: wrapped in double quotes, with embedded quotes doubled."""
    return '"' + name.replace('"', '""') + '"'


def backup_before_upgrade(resolved: str, backup_root: Path | None = None) -> Path | None:
    """Copy an existing database file that is about to be upgraded, and check the copy's row counts.

    Returns the backup path, or None when no backup is needed (new or already-current file).
    Raises RuntimeError and leaves the original untouched when the copy does not match.
    """
    source_path = _sqlite_file(resolved)
    if source_path is None:
        return None
    source = sqlite3.connect(source_path)
    try:
        stored = _stored_version(source)
        if stored is not None and stored >= SCHEMA_VERSION:
            return None
        counts = _table_counts(source)
        root = BACKUP_ROOT if backup_root is None else backup_root
        root.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        target_path = root / f"{source_path.stem}-pre-v{SCHEMA_VERSION}-{stamp}.db"
        target = sqlite3.connect(target_path)
        try:
            source.backup(target)
            copied = _table_counts(target)
        finally:
            target.close()
    finally:
        source.close()
    if copied != counts:
        raise RuntimeError(f"Backup verification failed; upgrade stopped. Backup at {target_path}.")
    return target_path


def _migrate_existing(session: Session, current: int, report: dict) -> None:
    if current > SCHEMA_VERSION:
        raise RuntimeError(
            f"Database schema version {current} is newer than this code ({SCHEMA_VERSION})."
        )
    if current < SCHEMA_VERSION:
        for version in range(current + 1, SCHEMA_VERSION + 1):
            report["steps"][version] = MIGRATIONS[version](session)
        report["migrated_from"] = current
        session.execute(delete(SchemaVersion))
        session.add(SchemaVersion(version=SCHEMA_VERSION))


# Set to 1 to allow an existing file to be upgraded. Without it, an upgrade is refused before any change is made.
ALLOW_MIGRATION_ENV = "JOBMATE_ALLOW_MIGRATION"


class MigrationNotApproved(RuntimeError):
    """An existing database needs an upgrade and the upgrade was not approved. Nothing was changed."""


def _needs_upgrade(resolved: str) -> bool:
    path = _sqlite_file(resolved)
    if path is None or not _has_existing_tables(resolved):
        return False
    connection = sqlite3.connect(path)
    try:
        stored = _stored_version(connection)
    finally:
        connection.close()
    return (LEGACY_VERSION if stored is None else stored) < SCHEMA_VERSION


def init_db(url: str | None = None) -> dict:
    """Create missing tables, bring an older schema up to date, and record the version.

    Safe to run more than once. Returns a report of the migration steps that ran (empty on a
    fresh or current database).
    """
    resolved = url or database_url()
    if _needs_upgrade(resolved) and os.getenv(ALLOW_MIGRATION_ENV, "").strip() != "1":
        raise MigrationNotApproved(
            f"This database needs an upgrade to schema {SCHEMA_VERSION}. It was not changed. "
            f"Set {ALLOW_MIGRATION_ENV}=1 to allow the upgrade (a verified backup is taken first)."
        )
    backup_path = backup_before_upgrade(resolved)
    had_tables = _has_existing_tables(resolved)
    Base.metadata.create_all(get_engine(resolved))
    report: dict = {"migrated_from": None, "steps": {}, "backup_path": backup_path}
    with _raw_session(resolved) as session:
        current = session.scalar(select(SchemaVersion.version))
        if current is None and not had_tables:
            session.add(SchemaVersion(version=SCHEMA_VERSION))
        else:
            _migrate_existing(session, LEGACY_VERSION if current is None else current, report)
    _initialised_urls.add(resolved)
    return report


def schema_version(url: str | None = None) -> int | None:
    with session_scope(url) as session:
        return session.scalar(select(SchemaVersion.version))
