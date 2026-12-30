import pytest
from sqlalchemy import inspect, text

from src.db.database import SCHEMA_VERSION, get_engine, init_db, schema_version


@pytest.fixture
def url(tmp_path):
    return f"sqlite:///{(tmp_path / 'schema.db').as_posix()}"


def test_init_creates_every_table(url):
    init_db(url)

    tables = set(inspect(get_engine(url)).get_table_names())

    assert {
        "users", "profiles", "profile_versions", "resumes", "jobs",
        "saved_jobs", "applications", "application_events", "schema_version",
    } <= tables


def test_init_records_schema_version_and_is_safe_to_repeat(url):
    init_db(url)
    init_db(url)

    assert schema_version(url) == SCHEMA_VERSION
    with get_engine(url).connect() as connection:
        rows = connection.execute(text("SELECT COUNT(*) FROM schema_version")).scalar()
    assert rows == 1


def test_newer_database_schema_is_refused(url):
    init_db(url)
    with get_engine(url).begin() as connection:
        connection.execute(text("UPDATE schema_version SET version = :v"), {"v": SCHEMA_VERSION + 1})

    with pytest.raises(RuntimeError, match="newer"):
        init_db(url)


def test_foreign_keys_are_enforced(url):
    init_db(url)

    with pytest.raises(Exception):
        with get_engine(url).begin() as connection:
            connection.execute(text(
                "INSERT INTO profiles (owner_id, name, created_at) VALUES (999, 'x', 'now')"
            ))
