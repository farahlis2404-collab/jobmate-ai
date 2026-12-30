"""One-time import of the old JSON files into jobmate.db.

What is imported:
- data/users.json: accounts, with the existing salt and password hash, so logins keep working.
- data/profiles/<account folder>/: each profile's saved versions (history first, then the current file).
- Top-level profile files (from before per-account folders) go to the owner account you choose.
- data/applications.json: all records go to the owner account you choose.

Source files are read only and left in place. Running the import again adds nothing new
(profile versions that already exist are skipped, and applications are not re-imported unless forced).

Usage:
    python -m src.db.json_import --owner you@example.com
"""

import argparse
import json
from dataclasses import dataclass, field
from pathlib import Path

from src.db.database import init_db, session_scope
from src.db.repositories import ApplicationRepository, UserRepository
from src.db.stores import DbApplicationStore
from src.services.profiles import profile_history, save_profile
from src.tools.profile_manager import HISTORY_DIR_NAME, PROFILE_ROOT, user_profile_dir

DEFAULT_USERS_PATH = Path("data/users.json")
DEFAULT_APPLICATIONS_PATH = Path("data/applications.json")


@dataclass
class ImportReport:
    accounts_created: int = 0
    accounts_existing: int = 0
    profile_versions_added: int = 0
    profile_versions_existing: int = 0
    applications_imported: int = 0
    applications_skipped: str = ""
    skipped_profile_folders: list[str] = field(default_factory=list)
    owner: str = ""

    def summary_lines(self) -> list[str]:
        lines = [
            f"Owner account for shared data: {self.owner}",
            f"Accounts created: {self.accounts_created} (already present: {self.accounts_existing})",
            f"Profile versions added: {self.profile_versions_added} (already present: {self.profile_versions_existing})",
            f"Applications imported: {self.applications_imported}",
        ]
        if self.applications_skipped:
            lines.append(f"Applications skipped: {self.applications_skipped}")
        for folder in self.skipped_profile_folders:
            lines.append(f"Profile folder skipped (no matching account): {folder}")
        return lines


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def import_accounts(users_path: Path, report: ImportReport, database_url: str | None) -> list[str]:
    """Copy accounts with their stored hashes. Returns the emails found in the file."""
    if not users_path.is_file():
        return []
    entries = _read_json(users_path)
    emails = []
    with session_scope(database_url) as session:
        users = UserRepository(session)
        for entry in entries:
            email = str(entry["email"]).strip().lower()
            emails.append(email)
            if users.get_by_email(email) is not None:
                report.accounts_existing += 1
                continue
            users.create(email, password_hash=entry["password_hash"], salt=entry["salt"])
            report.accounts_created += 1
    return emails


def _profile_files_in_order(folder: Path) -> list[tuple[str, dict]]:
    """(profile name, data) for every saved version in a folder, oldest first, current file last."""
    versions: list[tuple[str, dict]] = []
    history_dir = folder / HISTORY_DIR_NAME
    if history_dir.is_dir():
        for path in sorted(history_dir.glob("*__*.json")):
            name = path.stem.split("__", 1)[0]
            versions.append((name, _read_json(path)))
    for path in sorted(folder.glob("*.json")):
        versions.append((path.stem, _read_json(path)))
    return versions


def _import_versions(owner: str, versions: list[tuple[str, dict]], report: ImportReport,
                     database_url: str | None) -> None:
    for name, data in versions:
        already = [version["data"] for version in profile_history(owner, name, database_url)]
        if data in already:
            report.profile_versions_existing += 1
            continue
        save_profile(owner, name, data, database_url)
        report.profile_versions_added += 1


def import_profiles(owner: str, emails: list[str], profiles_root: Path, report: ImportReport,
                    database_url: str | None) -> None:
    """Per-account folders go to their accounts. Loose top-level files go to the owner."""
    if not profiles_root.is_dir():
        return

    for email in emails:
        folder = user_profile_dir(email, profiles_root)
        if folder.is_dir():
            _import_versions(email, _profile_files_in_order(folder), report, database_url)

    known_folders = {user_profile_dir(email, profiles_root).name for email in emails}
    for folder in sorted(path for path in profiles_root.iterdir() if path.is_dir()):
        has_files = any(folder.iterdir())
        if has_files and folder.name not in known_folders:
            report.skipped_profile_folders.append(str(folder))

    loose = [
        (path.stem, _read_json(path))
        for path in sorted(profiles_root.glob("*.json"))
    ]
    _import_versions(owner, loose, report, database_url)


def import_applications(owner: str, applications_path: Path, report: ImportReport,
                        database_url: str | None, force: bool) -> None:
    if not applications_path.is_file():
        report.applications_skipped = "no applications file"
        return
    records = _read_json(applications_path)
    if not isinstance(records, list):
        report.applications_skipped = "file does not contain a list"
        return

    store = DbApplicationStore(owner, database_url)
    existing = store.load_all()
    if existing and not force:
        report.applications_skipped = (
            f"{owner} already has {len(existing)} applications in the database; "
            "run with --force-applications to replace them"
        )
        return

    store.save_all(records)
    report.applications_imported = len(records)


def run_import(
    owner: str | None = None,
    users_path: Path = DEFAULT_USERS_PATH,
    profiles_root: Path = PROFILE_ROOT,
    applications_path: Path = DEFAULT_APPLICATIONS_PATH,
    database_url: str | None = None,
    force_applications: bool = False,
) -> ImportReport:
    init_db(database_url)
    report = ImportReport()
    emails = import_accounts(users_path, report, database_url)

    owner_email = (owner or (emails[0] if len(emails) == 1 else "")).strip().lower()
    if not owner_email:
        raise ValueError("Choose the owner account with --owner (more than one account was found).")
    if owner_email not in emails:
        with session_scope(database_url) as session:
            if UserRepository(session).get_by_email(owner_email) is None:
                raise ValueError(f"No account named {owner_email} in {users_path}.")
    report.owner = owner_email

    import_profiles(owner_email, emails, profiles_root, report, database_url)
    import_applications(owner_email, applications_path, report, database_url, force_applications)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Import JobMate JSON data into jobmate.db")
    parser.add_argument("--owner", help="Account that owns the shared applications and loose profiles")
    parser.add_argument("--users", type=Path, default=DEFAULT_USERS_PATH)
    parser.add_argument("--profiles", type=Path, default=PROFILE_ROOT)
    parser.add_argument("--applications", type=Path, default=DEFAULT_APPLICATIONS_PATH)
    parser.add_argument("--force-applications", action="store_true",
                        help="Replace applications already stored for the owner")
    args = parser.parse_args()

    report = run_import(
        owner=args.owner,
        users_path=args.users,
        profiles_root=args.profiles,
        applications_path=args.applications,
        force_applications=args.force_applications,
    )
    for line in report.summary_lines():
        print(line)


if __name__ == "__main__":
    main()
