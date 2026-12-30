"""Folder names for files that belong to one account.

Each account gets its own folder, named from a hash of its email, so two accounts never share a path.
The hash is the same one the Chroma collection names already use (see application_memory_workflow).
"""

import hashlib
from pathlib import Path

OWNER_KEY_LENGTH = 12
OUTPUT_ROOT = Path("outputs") / "users"
UPLOAD_ROOT = Path("data") / "uploads"
EMBEDDING_CACHE_ROOT = Path("data") / "embedding_cache"
SHARED_OWNER_FOLDER = "local"
APPLICATION_FOLDER = "applications"
PASTED_JD_NAME = "pasted_jd.txt"


def owner_key(owner_email: str) -> str:
    """A short, stable, non-reversible folder name for one account."""
    normalised = (owner_email or "").strip().lower()
    if not normalised:
        raise ValueError("An account is needed to choose a private folder.")
    return hashlib.sha256(normalised.encode("utf-8")).hexdigest()[:OWNER_KEY_LENGTH]


# Each root is read when the function runs, not when this module is imported. That lets a test
# point the roots at a temporary folder, so no test writes to the real data/ or outputs/ folders.


def owner_output_dir(owner_email: str, root: Path | None = None) -> str:
    """Where this account's analysis files go, e.g. outputs/users/<key>/applications."""
    base = OUTPUT_ROOT if root is None else Path(root)
    return str(base / owner_key(owner_email) / APPLICATION_FOLDER)


def owner_upload_dir(owner_email: str, subfolder: str = "", root: Path | None = None) -> Path:
    """This account's upload folder, optionally with a subfolder such as 'resumes'."""
    base_root = UPLOAD_ROOT if root is None else Path(root)
    base = base_root / owner_key(owner_email)
    return base / subfolder if subfolder else base


def pasted_jd_path(owner_email: str, root: Path | None = None) -> Path:
    """Where this account's pasted job description is written before analysis."""
    base = UPLOAD_ROOT if root is None else Path(root)
    return base / owner_key(owner_email) / PASTED_JD_NAME


def embedding_cache_path(owner_folder: str, provider: str, model_name: str,
                         root: Path | None = None) -> Path:
    """Vector cache file for one account and one embedding model.

    `owner_folder` is the owner key, or '' for the single-user JSON tools, which share one folder.
    """
    base = EMBEDDING_CACHE_ROOT if root is None else Path(root)
    safe_model = "".join(ch if ch.isalnum() else "_" for ch in model_name.lower()).strip("_") or "model"
    folder = owner_folder or SHARED_OWNER_FOLDER
    return base / folder / f"{provider}_{safe_model}.json"
