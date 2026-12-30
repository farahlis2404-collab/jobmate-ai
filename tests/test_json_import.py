import hashlib
import json
import secrets

import pytest

from src.auth.users import PBKDF2_ITERATIONS, verify_login
from src.db.database import session_scope
from src.db.json_import import run_import
from src.db.stores import DbApplicationStore
from src.services.profiles import profile_history, profile_names
from src.tools.profile_manager import slugify_profile_name

OWNER = "owner@example.com"
OTHER = "second@example.com"
PASSWORD = "owner-password-123"


def _account(email, password):
    salt = secrets.token_bytes(16)
    return {
        "email": email,
        "salt": salt.hex(),
        "password_hash": hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ITERATIONS).hex(),
    }


def _record(app_id):
    return {
        "id": app_id,
        "company": "Acme",
        "role": "Intern",
        "status": "applied",
        "match_score": 0.61,
        "notes": ["follow up"],
        "created_at": "2026-12-01 10:00:00",
        "updated_at": "2026-12-02 10:00:00",
    }


@pytest.fixture
def legacy(tmp_path):
    users_path = tmp_path / "users.json"
    users_path.write_text(json.dumps([_account(OWNER, PASSWORD)]), encoding="utf-8")

    profiles_root = tmp_path / "profiles"
    folder = profiles_root / slugify_profile_name(OWNER)
    (folder / "history").mkdir(parents=True)
    (folder / "history" / "main__20261201-100000-000001.json").write_text(json.dumps({"v": 1}), encoding="utf-8")
    (folder / "history" / "main__20261202-100000-000001.json").write_text(json.dumps({"v": 2}), encoding="utf-8")
    (folder / "main.json").write_text(json.dumps({"v": 2}), encoding="utf-8")
    (profiles_root / "loose.json").write_text(json.dumps({"v": "loose"}), encoding="utf-8")
    stranger = profiles_root / "stranger-example-com"
    stranger.mkdir()
    (stranger / "x.json").write_text("{}", encoding="utf-8")

    applications_path = tmp_path / "applications.json"
    applications_path.write_text(json.dumps([_record("a-1"), _record("a-2")]), encoding="utf-8")

    return {
        "users_path": users_path,
        "profiles_root": profiles_root,
        "applications_path": applications_path,
        "database_url": f"sqlite:///{(tmp_path / 'import.db').as_posix()}",
    }


def _run(legacy, **overrides):
    options = {**legacy, **overrides}
    return run_import(owner=options.pop("owner", OWNER), **options)


def test_imported_account_keeps_its_password(legacy):
    _run(legacy)

    assert verify_login(OWNER, PASSWORD, legacy["database_url"]) is True
    assert verify_login(OWNER, "not-the-password", legacy["database_url"]) is False


def test_profile_versions_are_imported_in_order_without_duplicating_current(legacy):
    _run(legacy)

    versions = profile_history(OWNER, "main", legacy["database_url"])
    assert [version["data"]["v"] for version in versions] == [2, 1]


def test_loose_profile_files_go_to_the_owner(legacy):
    _run(legacy)

    assert "loose" in profile_names(OWNER, legacy["database_url"])


def test_folder_without_an_account_is_reported_and_not_imported(legacy):
    report = _run(legacy)

    assert any("stranger-example-com" in folder for folder in report.skipped_profile_folders)
    assert profile_names("stranger@example.com", legacy["database_url"]) == []


def test_applications_are_imported_for_the_owner(legacy):
    report = _run(legacy)

    records = DbApplicationStore(OWNER, legacy["database_url"]).load_all()
    assert report.applications_imported == 2
    assert [r["id"] for r in records] == ["a-1", "a-2"]
    assert records[0]["notes"] == ["follow up"]
    assert records[0]["match_score"] == 0.61


def test_running_the_import_again_adds_nothing(legacy):
    first = _run(legacy)
    second = _run(legacy)

    assert first.accounts_created == 1
    assert second.accounts_created == 0
    assert second.profile_versions_added == 0
    assert second.applications_imported == 0
    assert "already has" in second.applications_skipped
    assert len(DbApplicationStore(OWNER, legacy["database_url"]).load_all()) == 2


def test_force_replaces_existing_applications(legacy):
    _run(legacy)
    legacy["applications_path"].write_text(json.dumps([_record("only-one")]), encoding="utf-8")

    _run(legacy, force_applications=True)

    assert [r["id"] for r in DbApplicationStore(OWNER, legacy["database_url"]).load_all()] == ["only-one"]


def test_source_files_are_left_unchanged(legacy):
    before = {path: path.read_bytes() for path in [legacy["users_path"], legacy["applications_path"]]}

    _run(legacy)

    assert {path: path.read_bytes() for path in before} == before


def test_two_accounts_need_an_explicit_owner(legacy):
    legacy["users_path"].write_text(
        json.dumps([_account(OWNER, PASSWORD), _account(OTHER, PASSWORD)]), encoding="utf-8"
    )

    with pytest.raises(ValueError, match="--owner"):
        _run(legacy, owner=None)


def test_unknown_owner_is_refused(legacy):
    with pytest.raises(ValueError, match="No account"):
        _run(legacy, owner="nobody@example.com")
