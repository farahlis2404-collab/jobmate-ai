import datetime
import json
from pathlib import Path
from typing import Protocol

from src.tools.application_status import canonical_records

EDITABLE_FIELDS = frozenset({"company", "role", "notes"})
# Fields an analysis run may refresh on an application that already exists (company, role and dates are kept).
MERGE_FIELDS = (
    "status", "match_score", "jd_path", "match_report_path",
    "cover_letter_path", "linkedin_message_path", "resume_bullets_path",
    "notes", "updated_at",
)
DEFAULT_TRACKER_PATH = "data/applications.json"
TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"


def _now_text() -> str:
    return datetime.datetime.now().strftime(TIMESTAMP_FORMAT)


class ApplicationNotFound(ValueError):
    """No application with the given id for this store's owner."""


class ApplicationStore(Protocol):
    """Where application records live. JsonFileStore for files, DbApplicationStore for accounts.

    update_one and insert_one change a single application, so a save never rewrites the others.
    """

    def load_all(self) -> list[dict]: ...

    def save_all(self, records: list[dict]) -> None: ...

    def update_one(self, app_id: str, changes: dict, move_to_end: bool) -> None: ...

    def insert_one(self, record: dict) -> None: ...


class JsonFileStore:
    """Records in one JSON file. Kept for the CLI, tests and one-off imports."""

    def __init__(self, path: str = DEFAULT_TRACKER_PATH):
        self.path = path

    def load_all(self) -> list[dict]:
        file_path = Path(self.path)
        if not file_path.is_file():
            return []
        content = file_path.read_text(encoding="utf-8").strip()
        if not content:
            return []
        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            return []
        return data if isinstance(data, list) else []

    def save_all(self, records: list[dict]) -> None:
        output_path = Path(self.path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(records, indent=2), encoding="utf-8")

    def update_one(self, app_id: str, changes: dict, move_to_end: bool) -> None:
        records = self.load_all()
        index = next((i for i, record in enumerate(records) if record.get("id") == app_id), None)
        if index is None:
            raise ApplicationNotFound("Application not found")
        updated = {**records[index], **changes}
        remaining = [record for i, record in enumerate(records) if i != index]
        self.save_all([*remaining, updated] if move_to_end else [*records[:index], updated, *records[index + 1:]])

    def insert_one(self, record: dict) -> None:
        self.save_all([*self.load_all(), record])


class ApplicationTracker:
    """Business rules for applications. The storage behind it is a path or an ApplicationStore."""

    def __init__(self, source: str | ApplicationStore = DEFAULT_TRACKER_PATH):
        if isinstance(source, str):
            self.store: ApplicationStore = JsonFileStore(source)
            self.app_tracker_path = source
        else:
            self.store = source
            self.app_tracker_path = None
        self.record: list[dict] | None = None

    def load_applications(self, path: str) -> list[dict]:
        return JsonFileStore(path).load_all()

    def save_applications(self, applications: list[dict]) -> None:
        records = canonical_records(applications)
        self.store.save_all(records)
        self.record = records

    def _records(self) -> list[dict]:
        if self.record is None:
            self.record = self.store.load_all()
        return self.record

    def add_application(self, record: dict) -> None:
        """Insert a new application, or update the analysis fields of an existing one."""
        self.record = None
        try:
            self.store.update_one(record["id"], {key: record[key] for key in MERGE_FIELDS if key in record},
                                  move_to_end=False)
        except ApplicationNotFound:
            self.store.insert_one(record)
        self.record = None

    def list_applications(self) -> list[dict]:
        return self._records()

    def find_application(self, id: str) -> dict | None:
        for record in self._records():
            if record.get("id") == id:
                return record
        return None

    def update_details(self, id: str, **changes) -> None:
        """Edit company, role or notes of one application. Other fields cannot be changed here."""
        unknown = set(changes) - EDITABLE_FIELDS
        if unknown:
            raise ValueError(f"Cannot edit: {', '.join(sorted(unknown))}")

        self._update_one({**changes, "updated_at": _now_text()}, move_to_end=False, app_id=id)

    def update_status(self, id: str, status: str) -> None:
        """Change the status and move the record to the end of the list."""
        self._update_one({"status": status, "updated_at": _now_text()}, move_to_end=True, app_id=id)

    def _update_one(self, changes: dict, move_to_end: bool, app_id: str) -> None:
        self.record = None
        self.store.update_one(app_id, changes, move_to_end=move_to_end)
        self.record = None
