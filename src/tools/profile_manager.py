import json
import re
from datetime import datetime
from pathlib import Path

PROFILE_ROOT = Path("data/profiles")
HISTORY_DIR_NAME = "history"
ANONYMOUS_OWNER = "anonymous"


def slugify_profile_name(name: str) -> str:
    name = name.lower().strip()
    name = re.sub(r"[^a-z0-9]+", "-", name)
    name = name.strip("-")
    return name or "default-profile"


def parse_comma_list(text: str) -> list[str]:
    return [item.strip() for item in text.split(",") if item.strip()]


def user_profile_dir(owner: str, root: Path = PROFILE_ROOT) -> Path:
    """Each signed-in account keeps its own profiles in its own folder."""
    return root / slugify_profile_name(owner or ANONYMOUS_OWNER)


def record_profile_version(owner: str, profile_name: str, profile: dict, root: Path = PROFILE_ROOT) -> str:
    """Keep a timestamped copy of a profile so earlier versions are not lost."""
    history_dir = user_profile_dir(owner, root) / HISTORY_DIR_NAME
    history_dir.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    version_path = history_dir / f"{slugify_profile_name(profile_name)}__{stamp}.json"
    version_path.write_text(json.dumps(profile, indent=2, ensure_ascii=False), encoding="utf-8")
    return str(version_path)


def save_user_profile(owner: str, profile_name: str, profile: dict, root: Path = PROFILE_ROOT) -> str:
    folder = user_profile_dir(owner, root)
    folder.mkdir(parents=True, exist_ok=True)

    profile_path = folder / f"{slugify_profile_name(profile_name)}.json"
    profile_path.write_text(json.dumps(profile, indent=2, ensure_ascii=False), encoding="utf-8")

    record_profile_version(owner, profile_name, profile, root)
    return str(profile_path)


def list_saved_profiles(owner: str, root: Path = PROFILE_ROOT) -> list[str]:
    folder = user_profile_dir(owner, root)
    if not folder.is_dir():
        return []
    return sorted(str(path) for path in folder.glob("*.json"))


def load_latest_profile(owner: str, root: Path = PROFILE_ROOT) -> dict | None:
    """The most recently saved profile for this owner, or None if there is none or it is unreadable."""
    paths = list_saved_profiles(owner, root)
    if not paths:
        return None
    newest = max(paths, key=lambda path: Path(path).stat().st_mtime)
    try:
        profile = json.loads(Path(newest).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return profile if isinstance(profile, dict) else None


def list_profile_history(owner: str, profile_name: str, root: Path = PROFILE_ROOT) -> list[str]:
    """Saved versions of one profile, newest first."""
    history_dir = user_profile_dir(owner, root) / HISTORY_DIR_NAME
    if not history_dir.is_dir():
        return []
    prefix = f"{slugify_profile_name(profile_name)}__"
    versions = [str(path) for path in history_dir.glob(f"{prefix}*.json")]
    return sorted(versions, reverse=True)
