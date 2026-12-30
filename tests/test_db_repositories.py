import pytest
from sqlalchemy.exc import IntegrityError

from src.db.database import session_scope
from src.db.repositories import (
    ApplicationRepository,
    JobRepository,
    ProfileRepository,
    ResumeRepository,
    SavedJobRepository,
    UserRepository,
)


@pytest.fixture
def url(tmp_path):
    return f"sqlite:///{(tmp_path / 'repo.db').as_posix()}"


def _record(app_id, **overrides):
    base = {
        "id": app_id,
        "company": "Acme",
        "role": "Data Intern",
        "status": "interested",
        "match_score": 0.5,
        "notes": [],
        "created_at": "2026-12-01 10:00:00",
        "updated_at": "2026-12-01 10:00:00",
    }
    return {**base, **overrides}


def test_user_email_is_unique(url):
    with session_scope(url) as session:
        UserRepository(session).create("a@example.com")

    with pytest.raises(IntegrityError):
        with session_scope(url) as session:
            UserRepository(session).create("a@example.com")


def test_ensure_returns_existing_user(url):
    with session_scope(url) as session:
        first = UserRepository(session).ensure("a@example.com")
        again = UserRepository(session).ensure("a@example.com")
        assert first.id == again.id


def test_application_round_trip_keeps_fields_order_and_unknown_keys(url):
    records = [
        _record("first-1", notes=["call back"], custom_field="kept"),
        _record("second-2", status="applied", match_report_path="outputs/r.md"),
    ]
    with session_scope(url) as session:
        owner = UserRepository(session).ensure("a@example.com")
        ApplicationRepository(session).save_records(owner.id, records)

    with session_scope(url) as session:
        owner = UserRepository(session).get_by_email("a@example.com")
        loaded = ApplicationRepository(session).list_records(owner.id)

    assert [r["id"] for r in loaded] == ["first-1", "second-2"]
    assert loaded[0]["notes"] == ["call back"]
    assert loaded[0]["custom_field"] == "kept"
    assert loaded[1]["match_report_path"] == "outputs/r.md"
    assert "jd_path" not in loaded[1]


def test_saving_records_logs_create_status_and_detail_events(url):
    with session_scope(url) as session:
        owner = UserRepository(session).ensure("a@example.com")
        repo = ApplicationRepository(session)
        repo.save_records(owner.id, [_record("x-1")])
        repo.save_records(owner.id, [_record("x-1", status="applied", company="Acme Labs")])

    with session_scope(url) as session:
        owner = UserRepository(session).get_by_email("a@example.com")
        events = ApplicationRepository(session).recent_events(owner.id)

    kinds = [event["event_type"] for event in events]
    assert kinds.count("created") == 1
    assert "status_changed" in kinds
    assert "details_updated" in kinds
    status_event = next(e for e in events if e["event_type"] == "status_changed")
    assert status_event["detail"] == "interested -> applied"


def test_records_missing_from_the_list_are_deleted(url):
    with session_scope(url) as session:
        owner = UserRepository(session).ensure("a@example.com")
        repo = ApplicationRepository(session)
        repo.save_records(owner.id, [_record("keep-1"), _record("drop-2")])
        repo.save_records(owner.id, [_record("keep-1")])

    with session_scope(url) as session:
        owner = UserRepository(session).get_by_email("a@example.com")
        assert [r["id"] for r in ApplicationRepository(session).list_records(owner.id)] == ["keep-1"]


def test_profile_versions_are_kept_newest_first(url):
    with session_scope(url) as session:
        owner = UserRepository(session).ensure("a@example.com")
        repo = ProfileRepository(session)
        repo.add_version(owner.id, "main", {"v": 1})
        repo.add_version(owner.id, "main", {"v": 2})

    with session_scope(url) as session:
        owner = UserRepository(session).get_by_email("a@example.com")
        versions = ProfileRepository(session).versions(owner.id, "main")
        latest = ProfileRepository(session).latest(owner.id)

    assert [v["data"]["v"] for v in versions] == [2, 1]
    assert latest == {"v": 2}


def test_saved_jobs_and_resumes_persist(url):
    with session_scope(url) as session:
        owner = UserRepository(session).ensure("a@example.com")
        job_id = JobRepository(session).find_or_create(owner.id, "Acme", "Data Intern", source_url="https://x")
        SavedJobRepository(session).save(owner.id, job_id)
        SavedJobRepository(session).save(owner.id, job_id)
        ResumeRepository(session).add(owner.id, "cv.pdf", "data/uploads/cv.pdf")

    with session_scope(url) as session:
        owner = UserRepository(session).get_by_email("a@example.com")
        assert len(SavedJobRepository(session).list_job_ids(owner.id)) == 1
        assert [r.filename for r in ResumeRepository(session).list_for_owner(owner.id)] == ["cv.pdf"]
