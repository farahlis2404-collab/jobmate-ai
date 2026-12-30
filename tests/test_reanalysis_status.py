"""Analysing a job again must not overwrite the user's application status or notes."""

import pytest

from src.db.stores import DbApplicationStore
from src.tools.application_tracker import ApplicationTracker, JsonFileStore
from src.workflows.job_analysis_workflow import record_for_tracker, run_job_analysis

OWNER = "reanalysis-owner@example.com"
SAMPLE_JD = "data/sample_jd.txt"
SAMPLE_PROFILE = "data/candidate_profile.example.json"
KEPT_STATUSES = ["applied", "interviewing", "offer", "rejected"]


def _analyse(tmp_path, tracker_source, run_name: str, notes: str = ""):
    """One analysis run with its own output folder, so the file paths show whether the run changed them."""
    out = tmp_path / run_name
    out.mkdir(parents=True, exist_ok=True)
    return run_job_analysis(
        jd_path=SAMPLE_JD,
        profile_path=SAMPLE_PROFILE,
        parsed_jd_output_path=str(out / "parsed_jd.json"),
        match_result_output_path=str(out / "match_result.json"),
        match_report_output_path=str(out / "match_report.md"),
        app_tracker_path=tracker_source,
        app_notes=notes,
        use_mock_llm=True,
        save_application=True,
        verbose=False,
    )


@pytest.mark.parametrize("status", KEPT_STATUSES + ["followed_up"])
def test_reanalysis_keeps_the_existing_status_and_creates_no_status_event(tmp_path, status):
    store = DbApplicationStore(OWNER)
    first = _analyse(tmp_path, store, "first")
    ApplicationTracker(store).update_status(first["application_id"], status)
    events_before = store.recent_events()

    second = _analyse(tmp_path, store, "second")

    record = ApplicationTracker(store).find_application(first["application_id"])
    assert second["application_id"] == first["application_id"]
    assert record["status"] == status
    assert store.recent_events() == events_before


@pytest.mark.parametrize("status", KEPT_STATUSES)
def test_reanalysis_keeps_the_existing_status_in_the_json_tracker(tmp_path, status):
    source = JsonFileStore(str(tmp_path / "applications.json"))
    first = _analyse(tmp_path, source, "first")
    ApplicationTracker(source).update_status(first["application_id"], status)

    _analyse(tmp_path, source, "second")

    assert ApplicationTracker(source).find_application(first["application_id"])["status"] == status


def test_reanalysis_does_not_create_a_second_application(tmp_path):
    store = DbApplicationStore(OWNER)
    _analyse(tmp_path, store, "first")
    _analyse(tmp_path, store, "second")

    assert len(ApplicationTracker(store).list_applications()) == 1


def test_a_new_application_gets_interested_and_one_created_event(tmp_path):
    store = DbApplicationStore(OWNER)

    result = _analyse(tmp_path, store, "first")

    assert ApplicationTracker(store).find_application(result["application_id"])["status"] == "interested"
    assert [event["event_type"] for event in store.recent_events()] == ["created"]


def test_reanalysis_keeps_earlier_notes_and_adds_the_new_one(tmp_path):
    store = DbApplicationStore(OWNER)
    first = _analyse(tmp_path, store, "first", notes="Call recruiter")

    _analyse(tmp_path, store, "second", notes="Follow up Friday")

    record = ApplicationTracker(store).find_application(first["application_id"])
    assert record["notes"] == ["Call recruiter", "Follow up Friday"]


def test_reanalysis_without_a_new_note_keeps_the_existing_notes(tmp_path):
    store = DbApplicationStore(OWNER)
    first = _analyse(tmp_path, store, "first", notes="Call recruiter")

    _analyse(tmp_path, store, "second")

    assert ApplicationTracker(store).find_application(first["application_id"])["notes"] == ["Call recruiter"]


def test_reanalysis_refreshes_the_analysis_paths_and_keeps_the_created_time(tmp_path):
    store = DbApplicationStore(OWNER)
    first = _analyse(tmp_path, store, "first")
    before = ApplicationTracker(store).find_application(first["application_id"])

    second = _analyse(tmp_path, store, "second")

    after = ApplicationTracker(store).find_application(first["application_id"])
    assert after["match_report_path"] == second["match_report_path"]
    assert after["match_report_path"] != before["match_report_path"]
    assert after["created_at"] == before["created_at"]


def test_record_for_tracker_uses_the_given_status_when_no_application_exists():
    record = {"id": "acme-analyst", "status": "interested", "notes": []}

    assert record_for_tracker(None, record) == record


def test_record_for_tracker_keeps_the_existing_status_and_notes_and_takes_new_analysis_fields():
    existing = {"id": "acme-analyst", "status": "offer", "notes": ["Negotiating"]}
    record = {"id": "acme-analyst", "status": "interested", "notes": ["New note"], "match_score": 0.7}

    merged = record_for_tracker(existing, record)

    assert merged["status"] == "offer"
    assert merged["notes"] == ["Negotiating", "New note"]
    assert merged["match_score"] == 0.7


def test_record_for_tracker_falls_back_to_the_given_status_when_the_stored_one_is_empty():
    existing = {"id": "acme-analyst", "status": "", "notes": []}
    record = {"id": "acme-analyst", "status": "interested", "notes": []}

    assert record_for_tracker(existing, record)["status"] == "interested"
