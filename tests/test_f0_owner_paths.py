"""F0: each account gets its own folder names, and the names never contain the email."""

import pytest

from src.tools.owner_paths import (
    APPLICATION_FOLDER,
    embedding_cache_path,
    owner_key,
    owner_output_dir,
    owner_upload_dir,
    pasted_jd_path,
)

ALICE = "alice-paths@example.com"
BOB = "bob-paths@example.com"


def test_the_same_account_always_gets_the_same_key_whatever_the_case_or_spacing():
    assert owner_key("  Alice-Paths@Example.com ") == owner_key(ALICE)


def test_emails_that_only_differ_in_punctuation_get_different_keys():
    # The profile folder slug maps all three to 'a-b-x-com'. The hash must keep them apart.
    keys = {owner_key("a.b@x.com"), owner_key("a-b@x.com"), owner_key("a_b@x.com")}

    assert len(keys) == 3


def test_an_empty_email_cannot_pick_a_folder():
    with pytest.raises(ValueError, match="private folder"):
        owner_key("   ")


def test_folder_names_never_contain_the_email(tmp_path):
    for path in (
        owner_output_dir(ALICE, root=tmp_path),
        str(pasted_jd_path(ALICE, root=tmp_path)),
        str(owner_upload_dir(ALICE, "resumes", root=tmp_path)),
        str(embedding_cache_path(owner_key(ALICE), "openai", "text-embedding-3-small", root=tmp_path)),
    ):
        assert "alice" not in path.lower()
        assert "example.com" not in path.lower()


def test_output_upload_and_cache_folders_differ_between_accounts(tmp_path):
    assert owner_output_dir(ALICE, root=tmp_path) != owner_output_dir(BOB, root=tmp_path)
    assert pasted_jd_path(ALICE, root=tmp_path) != pasted_jd_path(BOB, root=tmp_path)
    assert owner_upload_dir(ALICE, "resumes", root=tmp_path) != owner_upload_dir(BOB, "resumes", root=tmp_path)
    assert (
        embedding_cache_path(owner_key(ALICE), "openai", "m", root=tmp_path)
        != embedding_cache_path(owner_key(BOB), "openai", "m", root=tmp_path)
    )


def test_analysis_outputs_sit_in_an_applications_folder_under_the_account(tmp_path):
    folder = owner_output_dir(ALICE, root=tmp_path)

    assert folder.endswith(f"{owner_key(ALICE)}/{APPLICATION_FOLDER}") or folder.endswith(
        f"{owner_key(ALICE)}\\{APPLICATION_FOLDER}"
    )


def test_the_shared_folder_for_single_user_tools_is_separate_from_every_account(tmp_path):
    shared = embedding_cache_path("", "openai", "m", root=tmp_path)

    assert shared.parent.name == "local"
    assert shared.parent.name != owner_key(ALICE)


def test_model_names_are_made_safe_for_file_names(tmp_path):
    path = embedding_cache_path(owner_key(ALICE), "openai", "text/embedding: 3!", root=tmp_path)

    assert path.name == "openai_text_embedding__3.json"
