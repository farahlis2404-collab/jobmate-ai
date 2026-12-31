import os

import pytest

from src.db import database
from src.db.database import dispose_engines

# These modules are scripts that call the live OpenAI API when imported (no test functions).
# They are skipped unless JOBMATE_LIVE_TESTS=1, so offline runs never need a valid key.
LIVE_API_MODULES = [
    "test_chroma_retriever.py",
    "test_react_agent.py",
]
LIVE_TESTS_ENV = "JOBMATE_LIVE_TESTS"

if os.getenv(LIVE_TESTS_ENV) != "1":
    collect_ignore = list(LIVE_API_MODULES)


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    """Every test uses its own SQLite file, so tests never read or write data/jobmate.db."""
    monkeypatch.setenv("JOBMATE_DB_URL", f"sqlite:///{(tmp_path / 'test_jobmate.db').as_posix()}")
    monkeypatch.setattr(database, "BACKUP_ROOT", tmp_path / "db_backups")
    # Tests may upgrade their own scratch files. The guard test removes this to check the refusal.
    monkeypatch.setenv(database.ALLOW_MIGRATION_ENV, "1")
    yield
    dispose_engines()


@pytest.fixture(autouse=True)
def redirected_owner_folders(tmp_path, monkeypatch):
    """Per-account folders (outputs, uploads, exports, embedding cache) point at a temporary folder.

    Without this, a test that renders a page or runs a save writes into the real data/ and outputs/
    folders. The roots are read when each function runs, so these patches take effect.
    """
    import src.services.profile_export as profile_export
    import src.tools.owner_paths as owner_paths
    import src.ui.job_finder as job_finder
    import src.ui.page_views as page_views

    scratch = tmp_path / "owner_folders"
    monkeypatch.setattr(owner_paths, "OUTPUT_ROOT", scratch / "outputs")
    monkeypatch.setattr(owner_paths, "UPLOAD_ROOT", scratch / "uploads")
    monkeypatch.setattr(owner_paths, "EMBEDDING_CACHE_ROOT", scratch / "embedding_cache")
    monkeypatch.setattr(profile_export, "EXPORT_ROOT", scratch / "exports")
    monkeypatch.setattr(page_views, "EXPORT_ROOT", scratch / "exports")
    monkeypatch.setattr(job_finder, "UPLOAD_ROOT", scratch / "uploads")
