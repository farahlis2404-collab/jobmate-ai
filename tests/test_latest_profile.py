import json
import os

from src.tools.profile_manager import load_latest_profile, save_user_profile


def test_load_latest_profile_returns_none_when_no_profile_saved(tmp_path):
    assert load_latest_profile("nobody@example.com", root=tmp_path) is None


def test_load_latest_profile_returns_most_recently_modified_file(tmp_path):
    older = save_user_profile("owner@example.com", "first", {"name": "old"}, root=tmp_path)
    newer = save_user_profile("owner@example.com", "second", {"name": "new"}, root=tmp_path)
    os.utime(older, (1_000_000, 1_000_000))
    os.utime(newer, (2_000_000, 2_000_000))

    assert load_latest_profile("owner@example.com", root=tmp_path) == {"name": "new"}


def test_load_latest_profile_ignores_unreadable_file(tmp_path):
    path = save_user_profile("owner@example.com", "broken", {"x": 1}, root=tmp_path)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("{not json")

    assert load_latest_profile("owner@example.com", root=tmp_path) is None
