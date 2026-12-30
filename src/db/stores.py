"""Application storage for one account. Plugs into ApplicationTracker in place of a JSON file."""

from src.db.database import session_scope
from src.db.repositories import ApplicationRepository, UserRepository
from src.tools.application_status import canonical_records
from src.tools.application_tracker import ApplicationNotFound


class DbApplicationStore:
    """Applications for one owner account. Other accounts' rows are never read or written."""

    def __init__(self, owner_email: str, database_url: str | None = None):
        self.owner_email = owner_email.strip().lower()
        self.database_url = database_url

    def load_all(self) -> list[dict]:
        with session_scope(self.database_url) as session:
            owner = UserRepository(session).get_by_email(self.owner_email)
            if owner is None:
                return []
            return ApplicationRepository(session).list_records(owner.id)

    def save_all(self, records: list[dict]) -> None:
        with session_scope(self.database_url) as session:
            owner = UserRepository(session).ensure(self.owner_email)
            ApplicationRepository(session).save_records(owner.id, canonical_records(records))

    def update_one(self, app_id: str, changes: dict, move_to_end: bool) -> None:
        with session_scope(self.database_url) as session:
            owner = UserRepository(session).get_by_email(self.owner_email)
            if owner is None:
                raise ApplicationNotFound("Application not found")
            ApplicationRepository(session).update_one(owner.id, app_id, changes, move_to_end)

    def insert_one(self, record: dict) -> None:
        with session_scope(self.database_url) as session:
            owner = UserRepository(session).ensure(self.owner_email)
            ApplicationRepository(session).insert_one(owner.id, record)

    def recent_events(self, limit: int = 50) -> list[dict]:
        with session_scope(self.database_url) as session:
            owner = UserRepository(session).get_by_email(self.owner_email)
            if owner is None:
                return []
            return ApplicationRepository(session).recent_events(owner.id, limit)
