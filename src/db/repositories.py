"""Repository layer: the only code that runs SQL. Services and UI call these, never the ORM directly.

Every method that touches user data takes owner_id and filters on it, so one account cannot read
or change another account's rows.
"""

import hashlib
import json
import uuid
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from src.db.models import (
    AnalysisRun,
    Application,
    ApplicationEvent,
    InterviewPrep,
    Job,
    Profile,
    ProfileVersion,
    Resume,
    SavedJob,
    User,
)
from src.tools.application_status import canonical_records
from src.tools.application_tracker import ApplicationNotFound
from src.tools.job_identity import normalise_url

RECORD_COLUMN_FIELDS = (
    "company",
    "role",
    "status",
    "match_score",
    "jd_path",
    "match_report_path",
    "cover_letter_path",
    "linkedin_message_path",
    "resume_bullets_path",
    "created_at",
    "updated_at",
)
OPTIONAL_RECORD_FIELDS = (
    "match_score",
    "jd_path",
    "match_report_path",
    "cover_letter_path",
    "linkedin_message_path",
    "resume_bullets_path",
)
RECORD_KNOWN_KEYS = frozenset(RECORD_COLUMN_FIELDS + ("id", "notes"))
EVENT_CREATED = "created"
EVENT_STATUS = "status_changed"
EVENT_DETAILS = "details_updated"
EVENT_ANALYSIS_RUN = "analysis_run"
DETAIL_FIELDS = ("company", "role", "notes")
NOT_SET = "not specified"


def _now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class UserRepository:
    def __init__(self, session: Session):
        self.session = session

    def get_by_email(self, email: str) -> User | None:
        return self.session.scalar(select(User).where(User.email == email))

    def create(self, email: str, password_hash: str | None = None, salt: str | None = None) -> User:
        user = User(email=email, password_hash=password_hash, salt=salt, created_at=_now_text())
        self.session.add(user)
        self.session.flush()
        return user

    def ensure(self, email: str) -> User:
        """The account for this email, created without a password if it does not exist yet."""
        return self.get_by_email(email) or self.create(email)

    def list_all(self) -> list[User]:
        return list(self.session.scalars(select(User).order_by(User.id)))


class ProfileRepository:
    def __init__(self, session: Session):
        self.session = session

    def _get(self, owner_id: int, name: str) -> Profile | None:
        return self.session.scalar(
            select(Profile).where(Profile.owner_id == owner_id, Profile.name == name)
        )

    def names(self, owner_id: int) -> list[str]:
        return list(
            self.session.scalars(
                select(Profile.name).where(Profile.owner_id == owner_id).order_by(Profile.name)
            )
        )

    def add_version(self, owner_id: int, name: str, data: dict) -> int:
        profile = self._get(owner_id, name)
        if profile is None:
            profile = Profile(owner_id=owner_id, name=name, created_at=_now_text())
            self.session.add(profile)
            self.session.flush()
        version = ProfileVersion(
            profile_id=profile.id,
            data=json.dumps(data, ensure_ascii=False),
            created_at=_now_text(),
        )
        self.session.add(version)
        self.session.flush()
        return profile.id

    def versions(self, owner_id: int, name: str) -> list[dict]:
        """Saved versions of one profile, newest first."""
        profile = self._get(owner_id, name)
        if profile is None:
            return []
        rows = self.session.scalars(
            select(ProfileVersion)
            .where(ProfileVersion.profile_id == profile.id)
            .order_by(ProfileVersion.id.desc())
        )
        return [{"created_at": row.created_at, "data": json.loads(row.data)} for row in rows]

    def latest(self, owner_id: int) -> dict | None:
        """The most recently saved version across all of this owner's profiles."""
        row = self.session.scalar(
            select(ProfileVersion)
            .join(Profile, Profile.id == ProfileVersion.profile_id)
            .where(Profile.owner_id == owner_id)
            .order_by(ProfileVersion.id.desc())
            .limit(1)
        )
        return json.loads(row.data) if row else None


class ApplicationRepository:
    def __init__(self, session: Session):
        self.session = session

    def list_records(self, owner_id: int) -> list[dict]:
        rows = self.session.scalars(
            select(Application)
            .where(Application.owner_id == owner_id)
            .order_by(Application.position, Application.id)
        )
        return [to_record(row) for row in rows]

    def save_records(self, owner_id: int, records: list[dict]) -> None:
        """Make the owner's stored applications match `records` (insert, update, delete, keep order)."""
        existing = {
            row.app_id: row
            for row in self.session.scalars(select(Application).where(Application.owner_id == owner_id))
        }
        incoming_ids = {str(record["id"]) for record in records}

        for stale_id in set(existing) - incoming_ids:
            self.session.execute(delete(Application).where(Application.id == existing[stale_id].id))

        for position, record in enumerate(records):
            app_id = str(record["id"])
            row = existing.get(app_id)
            if row is None:
                row = _insert(self.session, owner_id, record, position)
            else:
                _update(self.session, row, record, position)

    def recent_events(self, owner_id: int, limit: int = 50) -> list[dict]:
        """Application events for this owner, newest first, with the application's company and role."""
        rows = self.session.execute(
            select(ApplicationEvent, Application.company, Application.role)
            .join(Application, Application.id == ApplicationEvent.application_id)
            .where(ApplicationEvent.owner_id == owner_id)
            .order_by(ApplicationEvent.id.desc())
            .limit(limit)
        )
        return [
            {
                "application_id": event.application_id,
                "company": company,
                "role": role,
                "event_type": event.event_type,
                "detail": event.detail,
                "created_at": event.created_at,
            }
            for event, company, role in rows
        ]

    def update_one(self, owner_id: int, app_id: str, changes: dict, move_to_end: bool) -> None:
        """Change one application in place; other applications are not touched."""
        row = self.session.scalar(
            select(Application).where(Application.owner_id == owner_id, Application.app_id == app_id)
        )
        if row is None:
            raise ApplicationNotFound("Application not found")
        merged = canonical_records([{**to_record(row), **changes}])[0]
        position = self._next_position(owner_id) if move_to_end else row.position
        _update(self.session, row, merged, position)

    def insert_one(self, owner_id: int, record: dict) -> None:
        _insert(self.session, owner_id, canonical_records([record])[0], self._next_position(owner_id))

    def _next_position(self, owner_id: int) -> int:
        last = self.session.scalar(select(func.max(Application.position)).where(Application.owner_id == owner_id))
        return 0 if last is None else last + 1

    def application_row_id(self, owner_id: int, app_id: str) -> int | None:
        return self.session.scalar(
            select(Application.id).where(Application.owner_id == owner_id, Application.app_id == app_id)
        )

    def log_event(self, owner_id: int, application_id: int, event_type: str, detail: str) -> None:
        _log(self.session, owner_id, application_id, event_type, detail)


class AnalysisRunRepository:
    def __init__(self, session: Session):
        self.session = session

    def insert(self, owner_id: int, application_id: int | None, fields: dict) -> AnalysisRun:
        row = AnalysisRun(owner_id=owner_id, application_id=application_id, created_at=_now_text(), **fields)
        self.session.add(row)
        self.session.flush()
        return row

    def list_for_owner(self, owner_id: int, limit: int = 50) -> list[dict]:
        rows = self.session.scalars(
            select(AnalysisRun)
            .where(AnalysisRun.owner_id == owner_id)
            .order_by(AnalysisRun.id.desc())
            .limit(limit)
        )
        return [run_to_record(row) for row in rows]

    def latest_completed_for_application(self, owner_id: int, application_id: int) -> dict | None:
        row = self.session.scalar(
            select(AnalysisRun)
            .where(
                AnalysisRun.owner_id == owner_id,
                AnalysisRun.application_id == application_id,
                AnalysisRun.status == "completed",
            )
            .order_by(AnalysisRun.id.desc())
            .limit(1)
        )
        return None if row is None else run_to_record(row)


def run_to_record(row: AnalysisRun) -> dict:
    return {
        "id": row.id,
        "application_id": row.application_id,
        "input_hash": row.input_hash,
        "status": row.status,
        "match_score": row.match_score,
        "parsed_jd_json": row.parsed_jd_json,
        "match_result_json": row.match_result_json,
        "match_report_md": row.match_report_md,
        "options_json": row.options_json,
        "error": row.error,
        "skill_breakdown_json": row.skill_breakdown_json,
        "created_at": row.created_at,
    }


def to_record(row: Application) -> dict:
    """Rebuild the record shape the tracker and UI already use."""
    record = {**json.loads(row.extra), "id": row.app_id, "notes": json.loads(row.notes)}
    for field in RECORD_COLUMN_FIELDS:
        value = getattr(row, field)
        if field in OPTIONAL_RECORD_FIELDS and value is None:
            continue
        record[field] = value
    return record


def _extra_fields(record: dict) -> str:
    return json.dumps({key: value for key, value in record.items() if key not in RECORD_KNOWN_KEYS},
                      ensure_ascii=False, default=str)


def _insert(session: Session, owner_id: int, record: dict, position: int) -> Application:
    row = Application(
        owner_id=owner_id,
        app_id=str(record["id"]),
        position=position,
        notes=json.dumps(record.get("notes") or [], ensure_ascii=False),
        extra=_extra_fields(record),
        **{field: record.get(field) for field in RECORD_COLUMN_FIELDS},
    )
    row.company = row.company or NOT_SET
    row.role = row.role or NOT_SET
    row.status = row.status or NOT_SET
    session.add(row)
    session.flush()
    _log(session, owner_id, row.id, EVENT_CREATED, f"{row.company} - {row.role}")
    return row


def _update(session: Session, row: Application, record: dict, position: int) -> None:
    changes = _changed_fields(row, record)
    row.position = position
    row.notes = json.dumps(record.get("notes") or [], ensure_ascii=False)
    row.extra = _extra_fields(record)
    for field in RECORD_COLUMN_FIELDS:
        setattr(row, field, record.get(field))
    row.company = row.company or NOT_SET
    row.role = row.role or NOT_SET
    row.status = row.status or NOT_SET

    if "status" in changes:
        _log(session, row.owner_id, row.id, EVENT_STATUS, f"{changes['status'][0]} -> {row.status}")
    detail_changes = [field for field in DETAIL_FIELDS if field in changes]
    if detail_changes:
        _log(session, row.owner_id, row.id, EVENT_DETAILS, ", ".join(detail_changes))


def _changed_fields(row: Application, record: dict) -> dict:
    """Fields whose stored value differs from the incoming record: {field: (old, new)}."""
    changes = {}
    for field in ("company", "role", "status"):
        old = getattr(row, field)
        new = record.get(field) or NOT_SET
        if old != new:
            changes[field] = (old, new)
    old_notes = json.loads(row.notes)
    if old_notes != (record.get("notes") or []):
        changes["notes"] = (old_notes, record.get("notes") or [])
    return changes


def _log(session: Session, owner_id: int, application_id: int, event_type: str, detail: str) -> None:
    session.add(ApplicationEvent(
        owner_id=owner_id,
        application_id=application_id,
        event_type=event_type,
        detail=detail,
        created_at=_now_text(),
    ))


def job_key(source_url: str | None) -> str:
    """Identity of a job row for one account.

    A posting with a link is keyed by its normalised link, so the same link is always the same row.
    A posting without a link gets a fresh key: company and role matches are only possible duplicates,
    which the user confirms, so they must never collide at the database level.
    """
    url = normalise_url(source_url)
    if url:
        return hashlib.sha256(f"url|{url}".encode("utf-8")).hexdigest()
    return uuid.uuid4().hex


class JobRepository:
    def __init__(self, session: Session):
        self.session = session

    def find_or_create(self, owner_id: int, company: str, role: str, source_url: str | None = None,
                       jd_text: str | None = None) -> int:
        """The job id for this posting. A posting already stored for this owner is reused, never duplicated."""
        key = job_key(source_url)
        job = self.session.scalar(select(Job).where(Job.owner_id == owner_id, Job.job_key == key))
        if job is None:
            job = Job(owner_id=owner_id, job_key=key, company=company, role=role,
                      source_url=source_url or None, jd_text=jd_text or None, created_at=_now_text())
            self.session.add(job)
            self.session.flush()
        elif jd_text and not job.jd_text:
            job.jd_text = jd_text
        return job.id

    def list_for_owner(self, owner_id: int) -> list[Job]:
        return list(self.session.scalars(select(Job).where(Job.owner_id == owner_id).order_by(Job.id)))


class SavedJobRepository:
    def __init__(self, session: Session):
        self.session = session

    def save(self, owner_id: int, job_id: int) -> None:
        exists = self.session.scalar(
            select(SavedJob.id).where(SavedJob.owner_id == owner_id, SavedJob.job_id == job_id)
        )
        if exists is None:
            self.session.add(SavedJob(owner_id=owner_id, job_id=job_id, saved_at=_now_text()))
            self.session.flush()

    def remove(self, owner_id: int, job_id: int) -> bool:
        """Unsave a job for this owner. The job itself stays, since applications may refer to it."""
        result = self.session.execute(
            delete(SavedJob).where(SavedJob.owner_id == owner_id, SavedJob.job_id == job_id)
        )
        return result.rowcount > 0

    def list_job_ids(self, owner_id: int) -> list[int]:
        return list(self.session.scalars(
            select(SavedJob.job_id).where(SavedJob.owner_id == owner_id).order_by(SavedJob.id)
        ))

    def list_saved(self, owner_id: int) -> list[dict]:
        """Saved postings for this owner, most recently saved first."""
        rows = self.session.execute(
            select(SavedJob.saved_at, Job)
            .join(Job, Job.id == SavedJob.job_id)
            .where(SavedJob.owner_id == owner_id)
            .order_by(SavedJob.id.desc())
        )
        return [
            {
                "id": job.id,
                "company": job.company,
                "role": job.role,
                "source_url": job.source_url,
                "jd_text": job.jd_text,
                "saved_at": saved_at,
            }
            for saved_at, job in rows
        ]


class ResumeRepository:
    def __init__(self, session: Session):
        self.session = session

    def add(self, owner_id: int, filename: str, stored_path: str) -> int:
        resume = Resume(owner_id=owner_id, filename=filename, stored_path=stored_path,
                        uploaded_at=_now_text())
        self.session.add(resume)
        self.session.flush()
        return resume.id

    def list_for_owner(self, owner_id: int) -> list[Resume]:
        return list(self.session.scalars(
            select(Resume).where(Resume.owner_id == owner_id).order_by(Resume.id)
        ))


class InterviewPrepRepository:
    """Every method takes the owner id, so one account cannot read or write another account's rows."""

    def __init__(self, session: Session):
        self.session = session

    def run_for_owner(self, owner_id: int, run_id: int) -> AnalysisRun | None:
        return self.session.scalar(
            select(AnalysisRun).where(AnalysisRun.id == run_id, AnalysisRun.owner_id == owner_id)
        )

    def insert(self, owner_id: int, run_id: int, fields: dict) -> InterviewPrep:
        row = InterviewPrep(owner_id=owner_id, analysis_run_id=run_id, created_at=_now_text(), **fields)
        self.session.add(row)
        self.session.flush()
        return row

    def latest(self, owner_id: int, run_id: int, prompt_version: str, prompt_hash: str) -> dict | None:
        row = self.session.scalar(
            select(InterviewPrep)
            .where(
                InterviewPrep.owner_id == owner_id,
                InterviewPrep.analysis_run_id == run_id,
                InterviewPrep.prompt_version == prompt_version,
                InterviewPrep.prompt_hash == prompt_hash,
            )
            .order_by(InterviewPrep.id.desc())
            .limit(1)
        )
        return None if row is None else prep_to_record(row)

    def list_for_run(self, owner_id: int, run_id: int) -> list[dict]:
        rows = self.session.scalars(
            select(InterviewPrep)
            .where(InterviewPrep.owner_id == owner_id, InterviewPrep.analysis_run_id == run_id)
            .order_by(InterviewPrep.id.desc())
        )
        return [prep_to_record(row) for row in rows]


def prep_to_record(row: InterviewPrep) -> dict:
    return {
        "id": row.id,
        "analysis_run_id": row.analysis_run_id,
        "prompt_version": row.prompt_version,
        "prompt_hash": row.prompt_hash,
        "model": row.model,
        "content": json.loads(row.content_json),
        "created_at": row.created_at,
    }
