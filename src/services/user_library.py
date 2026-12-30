"""Uploaded resumes and saved jobs, per account."""

from src.db.database import session_scope
from src.db.repositories import JobRepository, ResumeRepository, SavedJobRepository, UserRepository
from src.tools.job_identity import same_company_and_role


def record_resume(owner_email: str, filename: str, stored_path: str, database_url: str | None = None) -> int:
    with session_scope(database_url) as session:
        owner = UserRepository(session).ensure(owner_email.strip().lower())
        return ResumeRepository(session).add(owner.id, filename, stored_path)


def list_resumes(owner_email: str, database_url: str | None = None) -> list[dict]:
    with session_scope(database_url) as session:
        owner = UserRepository(session).get_by_email(owner_email.strip().lower())
        if owner is None:
            return []
        return [
            {"filename": resume.filename, "stored_path": resume.stored_path, "uploaded_at": resume.uploaded_at}
            for resume in ResumeRepository(session).list_for_owner(owner.id)
        ]


class PossibleDuplicateError(Exception):
    """A saved job with the same company and role exists and no link was given to tell them apart.

    The caller shows `matches` and saves again with confirm_different=True if the user says it is a different job.
    """

    def __init__(self, matches: list[dict]):
        super().__init__("A saved job with the same company and role already exists.")
        self.matches = matches


def save_job(owner_email: str, company: str, role: str, source_url: str | None = None,
             jd_text: str | None = None, database_url: str | None = None,
             confirm_different: bool = False) -> int:
    """Save a job posting for this account.

    - Same normalised link as a saved job: definite duplicate, the existing job id is returned.
    - No link and same company and role as a saved job: PossibleDuplicateError, unless confirm_different.
    """
    company = (company or "").strip()
    role = (role or "").strip()
    if not company or not role:
        raise ValueError("A saved job needs a company and a role.")
    url = (source_url or "").strip() or None
    with session_scope(database_url) as session:
        owner = UserRepository(session).ensure(owner_email.strip().lower())
        saved = SavedJobRepository(session)
        if url is None and not confirm_different:
            matches = [
                job for job in saved.list_saved(owner.id)
                if same_company_and_role(job["company"], job["role"], company, role)
            ]
            if matches:
                raise PossibleDuplicateError(matches)
        job_id = JobRepository(session).find_or_create(owner.id, company, role, url, jd_text)
        saved.save(owner.id, job_id)
        return job_id


def remove_saved_job(owner_email: str, job_id: int, database_url: str | None = None) -> bool:
    """Unsave a job. Returns False when this account has no such saved job (other accounts are never touched)."""
    with session_scope(database_url) as session:
        owner = UserRepository(session).get_by_email(owner_email.strip().lower())
        if owner is None:
            return False
        return SavedJobRepository(session).remove(owner.id, job_id)


def list_saved_jobs(owner_email: str, database_url: str | None = None) -> list[dict]:
    """Saved postings for this account, most recently saved first. Read from the saved_jobs table."""
    with session_scope(database_url) as session:
        owner = UserRepository(session).get_by_email(owner_email.strip().lower())
        if owner is None:
            return []
        return SavedJobRepository(session).list_saved(owner.id)
