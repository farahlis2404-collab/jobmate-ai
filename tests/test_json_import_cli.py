import json
import secrets
import hashlib

from src.auth.users import PBKDF2_ITERATIONS, verify_login
from src.db.json_import import main
from src.db.stores import DbApplicationStore
from src.tools.application_tracker import ApplicationTracker

OWNER = "cli-owner@example.com"
PASSWORD = "cli-password-123"


def _write_legacy_files(tmp_path):
    salt = secrets.token_bytes(16)
    account = {
        "email": OWNER,
        "salt": salt.hex(),
        "password_hash": hashlib.pbkdf2_hmac("sha256", PASSWORD.encode(), salt, PBKDF2_ITERATIONS).hex(),
    }
    users = tmp_path / "users.json"
    users.write_text(json.dumps([account]), encoding="utf-8")

    profiles = tmp_path / "profiles"
    profiles.mkdir()

    applications = tmp_path / "applications.json"
    applications.write_text(json.dumps([{
        "id": "cli-1",
        "company": "CliCo",
        "role": "Intern",
        "status": "applied",
        "match_score": 0.5,
        "notes": [],
        "created_at": "2026-12-01 10:00:00",
        "updated_at": "2026-12-01 10:00:00",
    }]), encoding="utf-8")
    return users, profiles, applications


def test_cli_import_moves_account_and_applications_into_the_database(tmp_path, monkeypatch, capsys):
    users, profiles, applications = _write_legacy_files(tmp_path)
    monkeypatch.setattr("sys.argv", [
        "json_import",
        "--owner", OWNER,
        "--users", str(users),
        "--profiles", str(profiles),
        "--applications", str(applications),
    ])

    main()

    assert verify_login(OWNER, PASSWORD) is True
    assert verify_login(OWNER, "wrong-password") is False
    assert [r["id"] for r in ApplicationTracker(DbApplicationStore(OWNER)).list_applications()] == ["cli-1"]
    assert capsys.readouterr().out.strip() != ""


def test_cli_import_run_twice_does_not_duplicate_applications(tmp_path, monkeypatch):
    users, profiles, applications = _write_legacy_files(tmp_path)
    monkeypatch.setattr("sys.argv", [
        "json_import",
        "--owner", OWNER,
        "--users", str(users),
        "--profiles", str(profiles),
        "--applications", str(applications),
    ])

    main()
    main()

    assert len(ApplicationTracker(DbApplicationStore(OWNER)).list_applications()) == 1
