"""F0: each account's analysis export lives in its own folder, even when two emails share a slug.

Uses the isolated test database from conftest.py and pytest's temporary folders only.
"""

import json

import pytest

import src.services.profile_export as profile_export
from src.services.profile_export import account_export_dir, export_profile_for_analysis
from src.services.profiles import save_profile
from src.tools.profile_manager import slugify_profile_name

# Two different accounts whose emails share one slug (the original collision).
FIRST = "a.b@x.com"
SECOND = "a-b@x.com"
PROFILE = "main"


def _save_colliding_profiles() -> None:
    assert slugify_profile_name(FIRST) == slugify_profile_name(SECOND) == "a-b-x-com"
    save_profile(FIRST, PROFILE, {"contact": {"name": "Alpha Owner"}})
    save_profile(SECOND, PROFILE, {"contact": {"name": "Bravo Owner"}})


def _contact_name(path: str) -> str:
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)["contact"]["name"]


@pytest.fixture
def colliding_accounts():
    _save_colliding_profiles()
    return FIRST, SECOND


def test_colliding_accounts_export_to_different_files(colliding_accounts, tmp_path):
    first, second = colliding_accounts

    first_path = export_profile_for_analysis(first, PROFILE, root=tmp_path)
    second_path = export_profile_for_analysis(second, PROFILE, root=tmp_path)

    assert first_path != second_path
    assert _contact_name(first_path) == "Alpha Owner"
    assert _contact_name(second_path) == "Bravo Owner"


def test_second_account_export_does_not_overwrite_the_first(colliding_accounts, tmp_path):
    first, second = colliding_accounts
    first_path = export_profile_for_analysis(first, PROFILE, root=tmp_path)
    before = open(first_path, "rb").read()

    export_profile_for_analysis(second, PROFILE, root=tmp_path)

    assert open(first_path, "rb").read() == before


def test_re_export_keeps_each_account_on_its_own_file(colliding_accounts, tmp_path):
    first, second = colliding_accounts
    export_profile_for_analysis(first, PROFILE, root=tmp_path)
    export_profile_for_analysis(second, PROFILE, root=tmp_path)

    save_profile(second, PROFILE, {"contact": {"name": "Bravo Edited"}})
    second_again = export_profile_for_analysis(second, PROFILE, root=tmp_path)
    first_again = export_profile_for_analysis(first, PROFILE, root=tmp_path)

    assert _contact_name(second_again) == "Bravo Edited"
    assert _contact_name(first_again) == "Alpha Owner"


def test_export_folder_is_the_account_id_not_the_slug_or_email(colliding_accounts, tmp_path):
    first, second = colliding_accounts
    first_path = export_profile_for_analysis(first, PROFILE, root=tmp_path)
    second_path = export_profile_for_analysis(second, PROFILE, root=tmp_path)

    first_account_folder = account_export_dir(first, root=tmp_path).parent.name
    second_account_folder = account_export_dir(second, root=tmp_path).parent.name
    assert first_account_folder.isdigit() and second_account_folder.isdigit()
    assert first_account_folder != second_account_folder

    for path in (first_path, second_path):
        assert "a-b-x-com" not in path
        assert "@" not in path
        assert "x.com" not in path


def test_collision_test_fails_against_the_old_slug_layout(tmp_path, monkeypatch):
    """Red-check: the collision test must FAIL when exports are keyed by the email slug.

    The old layout is patched in for this test only, and the real collision test runs against it.
    """
    def slug_keyed(owner_email, database_url=None, root=tmp_path):
        return root / slugify_profile_name(owner_email) / "profiles"

    _save_colliding_profiles()
    monkeypatch.setattr(profile_export, "account_export_dir", slug_keyed)

    with pytest.raises(AssertionError):
        test_colliding_accounts_export_to_different_files((FIRST, SECOND), tmp_path)


def test_legacy_slug_folder_is_left_untouched(colliding_accounts, tmp_path):
    first, _second = colliding_accounts
    legacy = tmp_path / "a-b-x-com" / f"{PROFILE}.json"
    legacy.parent.mkdir(parents=True)
    legacy.write_text('{"legacy": true}', encoding="utf-8")

    export_profile_for_analysis(first, PROFILE, root=tmp_path)

    assert legacy.read_text(encoding="utf-8") == '{"legacy": true}'


def test_account_export_dir_is_stable_for_the_same_account(colliding_accounts, tmp_path):
    first, _second = colliding_accounts

    assert account_export_dir(first, root=tmp_path) == account_export_dir(first, root=tmp_path)


def test_account_export_dir_creates_the_account_when_needed(tmp_path):
    folder = account_export_dir("first-export@example.com", root=tmp_path)

    assert folder.parent.name.isdigit()
    assert folder.name == "profiles"


def test_unknown_profile_still_refuses_to_export(colliding_accounts, tmp_path):
    first, _second = colliding_accounts

    with pytest.raises(ValueError, match="No saved profile"):
        export_profile_for_analysis(first, "not-saved", root=tmp_path)
