"""Lost-update fix: a change to one application never rewrites other applications from a stale snapshot."""

import pytest

from src.db.stores import DbApplicationStore
from src.tools.application_tracker import ApplicationTracker

OWNER = "alice@example.com"


def _record(app_id: str, company: str, role: str) -> dict:
    return {"id": app_id, "company": company, "role": role, "status": "interested", "notes": [],
            "match_score": None, "created_at": "2026-01-01 00:00:00", "updated_at": "2026-01-01 00:00:00"}


@pytest.fixture
def store(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'lost.db').as_posix()}"
    monkeypatch.setenv("JOBMATE_DB_URL", url)
    owner_store = DbApplicationStore(OWNER, database_url=url)
    ApplicationTracker(owner_store).add_application(_record("app-a", "Acme", "Analyst"))
    ApplicationTracker(owner_store).add_application(_record("app-b", "Beta", "Engineer"))
    return owner_store


def _by_id(store: DbApplicationStore) -> dict:
    return {record["id"]: record for record in ApplicationTracker(store).list_applications()}


def test_stale_status_change_does_not_revert_another_application(store):
    stale = ApplicationTracker(store)
    stale.list_applications()
    ApplicationTracker(store).update_status("app-b", "applied")

    stale.update_status("app-a", "interviewing")

    records = _by_id(store)
    assert records["app-a"]["status"] == "interviewing"
    assert records["app-b"]["status"] == "applied"


def test_stale_details_change_does_not_revert_another_application(store):
    stale = ApplicationTracker(store)
    stale.list_applications()
    ApplicationTracker(store).update_details("app-b", company="Beta Corp")

    stale.update_details("app-a", notes="call back Monday")

    records = _by_id(store)
    assert records["app-b"]["company"] == "Beta Corp"
    assert records["app-a"]["notes"] == ["call back Monday"]


def test_stale_add_does_not_drop_an_application_added_meanwhile(store):
    stale = ApplicationTracker(store)
    stale.list_applications()
    ApplicationTracker(store).add_application(_record("app-c", "Gamma", "Designer"))

    stale.add_application(_record("app-d", "Delta", "Writer"))

    assert set(_by_id(store)) == {"app-a", "app-b", "app-c", "app-d"}


def test_unknown_application_raises_not_found(store):
    tracker = ApplicationTracker(store)

    with pytest.raises(ValueError, match="Application not found"):
        tracker.update_status("missing", "applied")
    with pytest.raises(ValueError, match="Application not found"):
        tracker.update_details("missing", notes="x")


def test_status_moves_application_to_the_end_and_setting_same_status_logs_nothing(store):
    tracker = ApplicationTracker(store)
    events_before = len(store.recent_events(limit=100))

    tracker.update_status("app-a", "interested")
    assert len(store.recent_events(limit=100)) == events_before

    tracker.update_status("app-a", "applied")
    assert [record["id"] for record in tracker.list_applications()][-1] == "app-a"
    assert store.recent_events(limit=1)[0]["event_type"] == "status_changed"


def test_notes_typed_as_text_are_stored_as_one_entry(store):
    ApplicationTracker(store).update_details("app-a", notes="line one\nline two")

    assert _by_id(store)["app-a"]["notes"] == ["line one\nline two"]


def test_rerun_keeps_text_notes_whole():
    from src.services.analysis_history import record_for_tracker

    merged = record_for_tracker({"status": "applied", "notes": "call back"},
                                {"status": "interested", "notes": ["new analysis"]})

    assert merged["notes"] == ["call back", "new analysis"]
