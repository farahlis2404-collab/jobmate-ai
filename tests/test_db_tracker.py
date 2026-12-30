import pytest

from src.db.stores import DbApplicationStore
from src.tools.application_tracker import ApplicationTracker

OWNER = "owner@example.com"


def _record(app_id, status="applied"):
    return {
        "id": app_id,
        "company": "Acme",
        "role": "Intern",
        "status": status,
        "match_score": 0.5,
        "notes": [],
        "created_at": "2026-12-01 10:00:00",
        "updated_at": "2026-12-01 10:00:00",
    }


def test_update_status_moves_the_record_to_the_end():
    tracker = ApplicationTracker(DbApplicationStore(OWNER))
    tracker.add_application(_record("first"))
    tracker.add_application(_record("second"))

    tracker.update_status("first", "interviewing")

    assert [r["id"] for r in ApplicationTracker(DbApplicationStore(OWNER)).list_applications()] == ["second", "first"]


def test_update_details_changes_only_editable_fields():
    tracker = ApplicationTracker(DbApplicationStore(OWNER))
    tracker.add_application(_record("one"))

    tracker.update_details("one", company="Acme Labs", notes=["ask about RAG"])

    saved = ApplicationTracker(DbApplicationStore(OWNER)).find_application("one")
    assert saved["company"] == "Acme Labs"
    assert saved["notes"] == ["ask about RAG"]
    with pytest.raises(ValueError, match="Cannot edit"):
        tracker.update_details("one", match_score=1.0)


def test_unknown_application_raises():
    tracker = ApplicationTracker(DbApplicationStore(OWNER))

    with pytest.raises(ValueError, match="not found"):
        tracker.update_status("missing", "applied")


def test_add_application_updates_an_existing_record_in_place():
    tracker = ApplicationTracker(DbApplicationStore(OWNER))
    tracker.add_application(_record("dup", status="interested"))

    tracker.add_application(_record("dup", status="applied"))

    records = ApplicationTracker(DbApplicationStore(OWNER)).list_applications()
    assert [(r["id"], r["status"]) for r in records] == [("dup", "applied")]


def test_recorded_events_show_status_history():
    tracker = ApplicationTracker(DbApplicationStore(OWNER))
    tracker.add_application(_record("ev", status="interested"))
    tracker.update_status("ev", "applied")

    events = DbApplicationStore(OWNER).recent_events()

    assert "interested -> applied" in [event["detail"] for event in events]
