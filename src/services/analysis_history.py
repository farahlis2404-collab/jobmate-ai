"""Stores job analysis runs for one account, and tracks the application they belong to.

Saving an application and recording its run happen in one database transaction, so a run is never
stored without its application update and the other way round.
"""

from typing import Any

from sqlalchemy.orm import Session

from src.auth.users import normalise_email
from src.db.database import session_scope
from src.db.repositories import (
    EVENT_ANALYSIS_RUN,
    AnalysisRunRepository,
    ApplicationRepository,
    UserRepository,
)
from src.tools.application_status import canonical_records

# When an analysis re-runs an application, only these fields come from the new run.
# Company, role, creation time and imported extra fields keep their stored values (as the legacy tracker did).
RERUN_UPDATE_FIELDS = (
    "status",
    "match_score",
    "jd_path",
    "match_report_path",
    "cover_letter_path",
    "linkedin_message_path",
    "resume_bullets_path",
    "notes",
    "updated_at",
)
RUN_FIELDS = (
    "input_hash",
    "status",
    "match_score",
    "parsed_jd_json",
    "match_result_json",
    "match_report_md",
    "options_json",
    "error",
)


def record_for_tracker(existing: dict | None, record: dict) -> dict:
    """The record to save when an analysis runs, given the application already stored for the same id.

    A new application keeps the status it was given (interested by default).
    An existing application keeps the user's status and notes, and the analysis details
    (match score, file paths, timestamp) come from this run. Because the status is unchanged,
    saving creates no status_changed event.
    """
    if existing is None:
        return record
    return {
        **record,
        "status": existing.get("status") or record["status"],
        "notes": [*(existing.get("notes") or []), *record["notes"]],
    }


def _rerun_merge(existing: dict, incoming: dict) -> dict:
    return {**existing, **{field: incoming[field] for field in RERUN_UPDATE_FIELDS if field in incoming}}


def _save_application(session: Session, owner_id: int, application: dict) -> None:
    """Insert or merge one application in place, keeping every other application as it is."""
    apps = ApplicationRepository(session)
    records = apps.list_records(owner_id)
    existing = next((record for record in records if record["id"] == application["id"]), None)
    if existing is None:
        ordered = [*records, application]
    else:
        merged = _rerun_merge(existing, record_for_tracker(existing, application))
        ordered = [merged if record["id"] == application["id"] else record for record in records]
    apps.save_records(owner_id, canonical_records(ordered))


def _event_detail(run: dict) -> str:
    score = run.get("match_score")
    return f"{run['status']} (match {score})" if score is not None else run["status"]


def record_run(
    owner_email: str,
    run: dict[str, Any],
    application: dict | None = None,
    run_application_key: str | None = None,
    database_url: str | None = None,
) -> int:
    """Store one run for this owner and return its id.

    application: the tracked application record to save with this run (None when tracking is off).
    run_application_key: an existing application id to link the run to when nothing is saved.
    """
    with session_scope(database_url) as session:
        owner = UserRepository(session).ensure(normalise_email(owner_email))
        apps = ApplicationRepository(session)
        if application is not None:
            _save_application(session, owner.id, application)
        key = application["id"] if application is not None else run_application_key
        application_row_id = apps.application_row_id(owner.id, key) if key is not None else None
        row = AnalysisRunRepository(session).insert(
            owner.id, application_row_id, {field: run[field] for field in RUN_FIELDS}
        )
        if application_row_id is not None:
            apps.log_event(owner.id, application_row_id, EVENT_ANALYSIS_RUN, _event_detail(run))
        return row.id


def runs_for(owner_email: str, limit: int = 50, database_url: str | None = None) -> list[dict]:
    with session_scope(database_url) as session:
        owner = UserRepository(session).get_by_email(normalise_email(owner_email))
        if owner is None:
            return []
        return AnalysisRunRepository(session).list_for_owner(owner.id, limit)


def find_completed_run(owner_email: str, input_hash: str, database_url: str | None = None) -> dict | None:
    with session_scope(database_url) as session:
        owner = UserRepository(session).get_by_email(normalise_email(owner_email))
        if owner is None:
            return None
        return AnalysisRunRepository(session).find_completed_by_hash(owner.id, input_hash)
