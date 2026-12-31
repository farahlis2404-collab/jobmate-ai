import sqlite3

import pytest

from src.db.database import SCHEMA_VERSION, init_db, schema_version
from src.db.stores import DbApplicationStore
from src.tools.application_status import (
    CANONICAL_STATUSES,
    LEGACY_STATUS_MAP,
    canonical_records,
    is_canonical,
    normalise_status,
)
from src.tools.application_tracker import ApplicationTracker

OWNER = "status-owner@example.com"


def _record(app_id, status):
    return {
        "id": app_id,
        "company": "StatusCo",
        "role": "Analyst",
        "status": status,
        "match_score": 0.5,
        "notes": [],
        "created_at": "2026-12-01 10:00:00",
        "updated_at": "2026-12-01 10:00:00",
    }


def test_canonical_list_is_the_agreed_seven_statuses():
    assert CANONICAL_STATUSES == (
        "interested", "applied", "followed_up", "interviewing", "offer", "rejected", "withdrawn",
    )


def test_legacy_values_map_to_canonical_ones():
    assert normalise_status("interview") == "interviewing"
    assert normalise_status("closed") == "withdrawn"
    assert normalise_status(" interview ") == "interviewing"


def test_canonical_and_unknown_values_pass_through_unchanged():
    assert normalise_status("offer") == "offer"
    assert normalise_status("custom thing") == "custom thing"
    assert normalise_status(None) is None
    assert is_canonical("followed_up")
    assert not is_canonical("interview")


def test_every_legacy_value_maps_to_a_canonical_status():
    assert set(LEGACY_STATUS_MAP.values()) <= set(CANONICAL_STATUSES)


def test_canonical_records_copies_and_does_not_modify_the_input():
    original = [_record("a", "interview")]

    converted = canonical_records(original)

    assert converted[0]["status"] == "interviewing"
    assert original[0]["status"] == "interview"
    assert converted is not original


def test_tracker_writes_canonical_statuses_even_when_given_legacy_ones():
    store = DbApplicationStore(OWNER)
    ApplicationTracker(store).add_application(_record("a-1", "interview"))

    assert ApplicationTracker(store).find_application("a-1")["status"] == "interviewing"


def test_update_status_accepts_canonical_value_and_records_the_change():
    store = DbApplicationStore(OWNER)
    tracker = ApplicationTracker(store)
    tracker.add_application(_record("a-1", "applied"))

    tracker.update_status("a-1", "followed_up")

    assert ApplicationTracker(store).find_application("a-1")["status"] == "followed_up"
    assert ("status_changed", "applied -> followed_up") in [
        (event["event_type"], event["detail"]) for event in store.recent_events()
    ]


def _legacy_database(path):
    """A schema-1 database: jobs has no job_key column and applications still hold legacy statuses."""
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        CREATE TABLE schema_version (version INTEGER PRIMARY KEY);
        INSERT INTO schema_version (version) VALUES (1);
        CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL,
                            password_hash TEXT, salt TEXT, created_at TEXT);
        CREATE TABLE jobs (id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL,
                           company TEXT NOT NULL, role TEXT NOT NULL,
                           source_url TEXT, jd_text TEXT, created_at TEXT);
        CREATE TABLE applications (id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL,
                                   app_id TEXT NOT NULL, status TEXT NOT NULL);
        INSERT INTO users (id, email) VALUES (1, 'legacy@example.com');
        INSERT INTO applications (owner_id, app_id, status) VALUES
            (1, 'a-1', 'interview'), (1, 'a-2', 'closed'), (1, 'a-3', 'applied'), (1, 'a-4', 'mystery');
        """
    )
    connection.commit()
    connection.close()


def test_migration_rewrites_legacy_statuses_and_adds_job_key(tmp_path):
    url = f"sqlite:///{(tmp_path / 'legacy.db').as_posix()}"
    _legacy_database(tmp_path / "legacy.db")

    report = init_db(url)

    assert report["migrated_from"] == 1
    assert report["steps"][2]["status_updates"] == {"interview -> interviewing": 1, "closed -> withdrawn": 1}
    assert schema_version(url) == SCHEMA_VERSION == 4

    connection = sqlite3.connect(tmp_path / "legacy.db")
    statuses = dict(connection.execute("SELECT app_id, status FROM applications"))
    job_columns = {row[1] for row in connection.execute("PRAGMA table_info(jobs)")}
    connection.close()
    assert statuses == {"a-1": "interviewing", "a-2": "withdrawn", "a-3": "applied", "a-4": "mystery"}
    assert "job_key" in job_columns


def test_unknown_legacy_status_is_kept_and_reported_not_silently_changed(tmp_path):
    url = f"sqlite:///{(tmp_path / 'legacy.db').as_posix()}"
    _legacy_database(tmp_path / "legacy.db")

    init_db(url)

    connection = sqlite3.connect(tmp_path / "legacy.db")
    assert connection.execute("SELECT status FROM applications WHERE app_id = 'a-4'").fetchone() == ("mystery",)
    connection.close()


def test_running_the_migration_again_changes_nothing(tmp_path):
    url = f"sqlite:///{(tmp_path / 'legacy.db').as_posix()}"
    _legacy_database(tmp_path / "legacy.db")
    init_db(url)

    second = init_db(url)

    assert second["migrated_from"] is None
    assert second["steps"] == {}


def test_a_database_from_a_newer_build_is_refused(tmp_path):
    url = f"sqlite:///{(tmp_path / 'future.db').as_posix()}"
    init_db(url)
    connection = sqlite3.connect(tmp_path / "future.db")
    connection.execute("UPDATE schema_version SET version = ?", (SCHEMA_VERSION + 1,))
    connection.commit()
    connection.close()

    with pytest.raises(RuntimeError, match="newer than this code"):
        init_db(url)
