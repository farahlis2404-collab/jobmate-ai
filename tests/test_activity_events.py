"""Application events: what gets recorded, in what order, and whose events are returned."""

from src.db.stores import DbApplicationStore
from src.tools.application_tracker import ApplicationTracker

ALICE = "alice-events@example.com"
BOB = "bob-events@example.com"


def _record(app_id, company="EventCo", role="Analyst", status="applied", notes=None):
    return {
        "id": app_id,
        "company": company,
        "role": role,
        "status": status,
        "match_score": 0.5,
        "notes": notes or [],
        "created_at": "2026-12-01 10:00:00",
        "updated_at": "2026-12-01 10:00:00",
    }


def _events(owner, limit=50):
    return DbApplicationStore(owner).recent_events(limit)


def _pairs(events):
    return [(event["event_type"], event["detail"]) for event in events]


def test_creating_an_application_records_a_created_event():
    ApplicationTracker(DbApplicationStore(ALICE)).add_application(_record("c-1"))

    events = _events(ALICE)

    assert _pairs(events) == [("created", "EventCo - Analyst")]
    assert events[0]["company"] == "EventCo"
    assert events[0]["role"] == "Analyst"


def test_changing_the_status_records_old_and_new_values():
    tracker = ApplicationTracker(DbApplicationStore(ALICE))
    tracker.add_application(_record("s-1"))

    tracker.update_status("s-1", "interviewing")

    assert _pairs(_events(ALICE))[0] == ("status_changed", "applied -> interviewing")


def test_editing_company_role_or_notes_records_which_fields_changed():
    tracker = ApplicationTracker(DbApplicationStore(ALICE))
    tracker.add_application(_record("d-1"))

    tracker.update_details("d-1", company="EventCo Ltd", notes=["call back Monday"])

    assert _pairs(_events(ALICE))[0] == ("details_updated", "company, notes")


def test_saving_without_changes_records_nothing_new():
    store = DbApplicationStore(ALICE)
    tracker = ApplicationTracker(store)
    tracker.add_application(_record("n-1"))
    before = len(_events(ALICE))

    tracker.save_applications(tracker.list_applications())

    assert len(_events(ALICE)) == before


def test_events_come_back_newest_first_across_applications():
    tracker = ApplicationTracker(DbApplicationStore(ALICE))
    tracker.add_application(_record("first", company="FirstCo"))
    tracker.add_application(_record("second", company="SecondCo"))
    tracker.update_status("first", "offer")

    events = _events(ALICE)

    assert [event["company"] for event in events] == ["FirstCo", "SecondCo", "FirstCo"]
    assert [event["event_type"] for event in events] == ["status_changed", "created", "created"]


def test_limit_returns_only_the_newest_events():
    tracker = ApplicationTracker(DbApplicationStore(ALICE))
    for index in range(5):
        tracker.add_application(_record(f"lim-{index}", company=f"Co{index}"))

    events = _events(ALICE, limit=2)

    assert [event["company"] for event in events] == ["Co4", "Co3"]


def test_another_account_never_sees_these_events():
    ApplicationTracker(DbApplicationStore(ALICE)).add_application(_record("iso-1", company="AliceOnly"))
    ApplicationTracker(DbApplicationStore(BOB)).add_application(_record("iso-2", company="BobOnly"))

    alice_companies = {event["company"] for event in _events(ALICE)}
    bob_companies = {event["company"] for event in _events(BOB)}

    assert alice_companies == {"AliceOnly"}
    assert bob_companies == {"BobOnly"}


def test_an_account_with_no_applications_has_no_events():
    assert _events("nobody-events@example.com") == []
