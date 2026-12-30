"""Candidate profiles per account: saved versions in the database."""

from src.db.database import session_scope
from src.db.repositories import ProfileRepository, UserRepository
from src.tools.profile_manager import slugify_profile_name


def canonical_name(name: str) -> str:
    """'Resume Profile' and 'resume_profile' are the same profile."""
    return slugify_profile_name(name)


def _owner_id(session, owner_email: str, create: bool) -> int | None:
    users = UserRepository(session)
    owner = users.ensure(owner_email) if create else users.get_by_email(owner_email)
    return owner.id if owner else None


def save_profile(owner_email: str, name: str, profile: dict, database_url: str | None = None) -> None:
    """Store a new version of the named profile. Earlier versions are kept."""
    with session_scope(database_url) as session:
        owner_id = _owner_id(session, owner_email.strip().lower(), create=True)
        ProfileRepository(session).add_version(owner_id, canonical_name(name), profile)


def profile_names(owner_email: str, database_url: str | None = None) -> list[str]:
    with session_scope(database_url) as session:
        owner_id = _owner_id(session, owner_email.strip().lower(), create=False)
        if owner_id is None:
            return []
        return ProfileRepository(session).names(owner_id)


def load_profile(owner_email: str, name: str, database_url: str | None = None) -> dict | None:
    """The latest saved version of one named profile."""
    versions = profile_history(owner_email, name, database_url)
    return versions[0]["data"] if versions else None


def profile_history(owner_email: str, name: str, database_url: str | None = None) -> list[dict]:
    """Saved versions of one profile, newest first: [{'created_at', 'data'}]."""
    with session_scope(database_url) as session:
        owner_id = _owner_id(session, owner_email.strip().lower(), create=False)
        if owner_id is None:
            return []
        return ProfileRepository(session).versions(owner_id, canonical_name(name))


def load_latest_profile(owner_email: str, database_url: str | None = None) -> dict | None:
    """The most recently saved version across all of this account's profiles."""
    with session_scope(database_url) as session:
        owner_id = _owner_id(session, owner_email.strip().lower(), create=False)
        if owner_id is None:
            return None
        return ProfileRepository(session).latest(owner_id)
