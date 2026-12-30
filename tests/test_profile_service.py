import json

import pytest

from src.services.profile_export import export_profile_for_analysis
from src.services.profiles import load_profile, profile_history, profile_names, save_profile

OWNER = "owner@example.com"


def test_profile_names_are_canonical():
    save_profile(OWNER, "Resume Profile", {"v": 1})

    assert profile_names(OWNER) == ["resume-profile"]
    assert load_profile(OWNER, "resume_profile") == {"v": 1}


def test_latest_version_is_returned_and_history_is_kept():
    save_profile(OWNER, "main", {"v": 1})
    save_profile(OWNER, "main", {"v": 2})

    assert load_profile(OWNER, "main") == {"v": 2}
    assert [v["data"]["v"] for v in profile_history(OWNER, "main")] == [2, 1]


def test_export_writes_the_saved_profile_to_a_file(tmp_path):
    save_profile(OWNER, "main", {"skills": {"programming": ["Python"]}})

    path = export_profile_for_analysis(OWNER, "main", root=tmp_path)

    assert json.loads(open(path, encoding="utf-8").read()) == {"skills": {"programming": ["Python"]}}


def test_export_refuses_an_unknown_profile(tmp_path):
    with pytest.raises(ValueError, match="No saved profile"):
        export_profile_for_analysis(OWNER, "missing", root=tmp_path)
