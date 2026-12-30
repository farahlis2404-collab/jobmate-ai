from src.ui.job_finder import profile_display_name


def test_profile_file_name_becomes_readable_label():
    assert profile_display_name("data/profiles/default-profile.json") == "Default profile"


def test_underscores_become_spaces():
    assert profile_display_name("data/profiles/resume_profile_from_input.json") == "Resume profile from input"


def test_windows_path_is_handled():
    assert profile_display_name("data\\profiles\\default-profile.json") == "Default profile"
