"""Database connection, sessions and schema setup for JobMate (SQLite for now, PostgreSQL later).

The database URL comes from JOBMATE_DB_URL. The default is data/jobmate.db, which DBeaver can open
directly. Tests point the variable at a temporary file.
"""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, delete, event, select, text, update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from src.db.models import Application, Base, SchemaVersion
from src.tools.application_status import LEGACY_STATUS_MAP

DATABASE_URL_ENV = "JOBMATE_DB_URL"
DEFAULT_DATABASE_URL = "sqlite:///data/jobmate.db"
SCHEMA_VERSION = 2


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


MIGRATIONS = {2: _upgrade_to_v2}


def init_db(url: str | None = None) -> dict:
    """Create missing tables, bring an older schema up to date, and record the version.

    Safe to run more than once. Returns a report of the migration steps that ran (empty on a
    fresh or current database).
    """
    resolved = url or database_url()
    Base.metadata.create_all(get_engine(resolved))
    report: dict = {"migrated_from": None, "steps": {}}
    with _raw_session(resolved) as session:
        current = session.scalar(select(SchemaVersion.version))
        if current is None:
            session.add(SchemaVersion(version=SCHEMA_VERSION))
        elif current > SCHEMA_VERSION:
            raise RuntimeError(
                f"Database schema version {current} is newer than this code ({SCHEMA_VERSION})."
            )
        elif current < SCHEMA_VERSION:
            for version in range(current + 1, SCHEMA_VERSION + 1):
                report["steps"][version] = MIGRATIONS[version](session)
            report["migrated_from"] = current
            session.execute(delete(SchemaVersion))
            session.add(SchemaVersion(version=SCHEMA_VERSION))
    _initialised_urls.add(resolved)
    return report


def schema_version(url: str | None = None) -> int | None:
    with session_scope(url) as session:
        return session.scalar(select(SchemaVersion.version))
