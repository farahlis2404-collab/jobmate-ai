"""SQLAlchemy models. Every user-owned row carries owner_id, and reads filter on it (data isolation).

Dates are stored as text in the same "YYYY-MM-DD HH:MM:SS" format the JSON files used, so
imported records round-trip without changes. Lists and extra fields are stored as JSON text.
"""

from datetime import datetime

from sqlalchemy import (
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

EMAIL_MAX_LENGTH = 255
STATUS_MAX_LENGTH = 32
TEXT_DATE_LENGTH = 32


def _now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Base(DeclarativeBase):
    pass


class SchemaVersion(Base):
    __tablename__ = "schema_version"

    version: Mapped[int] = mapped_column(Integer, primary_key=True)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(EMAIL_MAX_LENGTH), unique=True, nullable=False)
    # Demo and anonymous owners have no password, so they cannot log in.
    password_hash: Mapped[str | None] = mapped_column(String(256), nullable=True)
    salt: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[str] = mapped_column(String(TEXT_DATE_LENGTH), default=_now_text)


class Profile(Base):
    __tablename__ = "profiles"
    __table_args__ = (UniqueConstraint("owner_id", "name", name="uq_profile_owner_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[str] = mapped_column(String(TEXT_DATE_LENGTH), default=_now_text)


class ProfileVersion(Base):
    __tablename__ = "profile_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), index=True)
    data: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[str] = mapped_column(String(TEXT_DATE_LENGTH), default=_now_text)


class Resume(Base):
    __tablename__ = "resumes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(512), nullable=False)
    uploaded_at: Mapped[str] = mapped_column(String(TEXT_DATE_LENGTH), default=_now_text)


class Job(Base):
    __tablename__ = "jobs"
    # One row per job posting per account. job_key is derived from the posting (see repositories.job_key).
    __table_args__ = (UniqueConstraint("owner_id", "job_key", name="uq_job_owner_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    job_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    company: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(255), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    jd_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String(TEXT_DATE_LENGTH), default=_now_text)


class SavedJob(Base):
    __tablename__ = "saved_jobs"
    __table_args__ = (UniqueConstraint("owner_id", "job_id", name="uq_saved_job_owner_job"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    saved_at: Mapped[str] = mapped_column(String(TEXT_DATE_LENGTH), default=_now_text)


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("owner_id", "app_id", name="uq_application_owner_app"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    app_id: Mapped[str] = mapped_column(String(255), nullable=False)
    job_id: Mapped[int | None] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True)
    company: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(STATUS_MAX_LENGTH), nullable=False)
    match_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    jd_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    match_report_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    cover_letter_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    linkedin_message_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    resume_bullets_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    # Order in the tracker list; update_status moves a record to the end, as the JSON tracker did.
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    # Fields the tracker does not model (kept so imported records are not lost).
    extra: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[str] = mapped_column(String(TEXT_DATE_LENGTH), nullable=False)
    updated_at: Mapped[str] = mapped_column(String(TEXT_DATE_LENGTH), nullable=False)


class ApplicationEvent(Base):
    __tablename__ = "application_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    detail: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[str] = mapped_column(String(TEXT_DATE_LENGTH), default=_now_text)


class AnalysisRun(Base):
    """One job analysis run for one account. Kept even when the application is not tracked.

    application_id is set when the run belongs to a tracked application. It uses SET NULL, not CASCADE,
    because ApplicationRepository.save_records removes stale application rows; the run history must survive.
    """

    __tablename__ = "analysis_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    application_id: Mapped[int | None] = mapped_column(
        ForeignKey("applications.id", ondelete="SET NULL"), nullable=True, index=True
    )
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    match_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    parsed_jd_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    match_result_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    match_report_md: Mapped[str] = mapped_column(Text, default="", nullable=False)
    options_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    error: Mapped[str] = mapped_column(Text, default="", nullable=False)
    # Per-job skills breakdown (F2b). NULL for runs made before schema 4; those are not recalculated.
    skill_breakdown_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String(TEXT_DATE_LENGTH), default=_now_text)


class InterviewPrep(Base):
    """Interview questions for one analysis run, generated on request and kept per prompt version.

    Each Generate or Regenerate adds a row; earlier rows are never overwritten. A row is written only
    after the model output has been validated, so a failed generation leaves no partial record.
    """

    __tablename__ = "interview_prep"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    analysis_run_id: Mapped[int] = mapped_column(
        ForeignKey("analysis_runs.id", ondelete="CASCADE"), index=True
    )
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    prompt_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    model: Mapped[str] = mapped_column(String(64), nullable=False)
    content_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[str] = mapped_column(String(TEXT_DATE_LENGTH), default=_now_text)
