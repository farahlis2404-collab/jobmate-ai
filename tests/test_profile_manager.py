import json

from src.tools.profile_manager import (
    list_profile_history,
    list_saved_profiles,
    save_user_profile,
    user_profile_dir,
)


def test_profiles_are_kept_per_owner(tmp_path):
    save_user_profile("farah@test.com", "my_resume", {"skills": {}}, root=tmp_path)
    save_user_profile("other@test.com", "other_resume", {"skills": {}}, root=tmp_path)

    farah = list_saved_profiles("farah@test.com", root=tmp_path)

    assert len(farah) == 1
    assert farah[0].endswith("my-resume.json")
    assert "farah-test-com" in farah[0]


def test_saving_twice_keeps_a_history_of_versions(tmp_path):
    save_user_profile("farah@test.com", "my_resume", {"v": 1}, root=tmp_path)
    save_user_profile("farah@test.com", "my_resume", {"v": 2}, root=tmp_path)

    versions = list_profile_history("farah@test.com", "my_resume", root=tmp_path)

    assert len(versions) == 2
    newest = json.loads(open(versions[0], encoding="utf-8").read())
    assert newest == {"v": 2}


def test_owner_without_profiles_gets_empty_list(tmp_path):
    assert list_saved_profiles("nobody@test.com", root=tmp_path) == []
    assert user_profile_dir("nobody@test.com", root=tmp_path).name == "nobody-test-com"
