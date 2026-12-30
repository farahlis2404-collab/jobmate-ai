"""Write a saved profile to a JSON file so the analysis workflows (which read files) can use it.

The database stays the source of truth. These files are regenerated on demand, live under
outputs/ (git-ignored), and are never read back as data.

The export folder is keyed by the account's database ID (users.id), which never changes.
The email slug is not used: two emails can share one slug (for example a.b@x.com and a-b@x.com),
and the slug must never decide whose files these are.

Rollback: the change is reverting this file and the one resume-parser call site in page_views.py.
Old exports under outputs/profiles/ are not read or deleted by this code.
"""

import json
from pathlib import Path

from src.db.database import session_scope
from src.db.repositories import UserRepository
from src.services.profiles import canonical_name, load_profile

EXPORT_ROOT = Path("outputs/users")
PROFILE_FOLDER_NAME = "profiles"


def account_export_dir(owner_email: str, database_url: str | None = None,
                       root: Path | None = None) -> Path:
    """The folder for one account's exports: <root>/<users.id>/profiles.

    The root is read when the function runs, so tests can redirect it without touching real folders.
    """
    base = EXPORT_ROOT if root is None else Path(root)
    with session_scope(database_url) as session:
        account = UserRepository(session).ensure(owner_email.strip().lower())
        account_id = account.id
    return base / str(account_id) / PROFILE_FOLDER_NAME


def export_profile_for_analysis(owner_email: str, name: str, database_url: str | None = None,
                                root: Path | None = None) -> str:
    data = load_profile(owner_email, name, database_url)
    if data is None:
        raise ValueError(f"No saved profile named {name!r} for this account.")
    folder = account_export_dir(owner_email, database_url, root)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{canonical_name(name)}.json"
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return str(path)
