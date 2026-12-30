from src.db.stores import DbApplicationStore
from src.services.profiles import load_latest_profile, profile_names, save_profile
from src.services.user_library import list_saved_jobs, save_job
from src.tools.application_tracker import ApplicationTracker
from src.workflows.application_memory_workflow import run_application_memory_query
from src.workflows.application_memory_workflow import _resolve_source

ALICE = "alice@example.com"
BOB = "bob@example.com"


def _record(app_id, company):
    return {
        "id": app_id,
        "company": company,
        "role": "Intern",
        "status": "interested",
        "match_score": 0.7,
        "notes": [],
        "created_at": "2026-12-01 10:00:00",
        "updated_at": "2026-12-01 10:00:00",
    }


def test_each_account_sees_only_its_own_applications():
    ApplicationTracker(DbApplicationStore(ALICE)).add_application(_record("shared-id", "AliceCo"))
    ApplicationTracker(DbApplicationStore(BOB)).add_application(_record("bob-1", "BobCo"))

    assert [r["company"] for r in ApplicationTracker(DbApplicationStore(ALICE)).list_applications()] == ["AliceCo"]
    assert [r["company"] for r in ApplicationTracker(DbApplicationStore(BOB)).list_applications()] == ["BobCo"]


def test_same_application_id_in_two_accounts_does_not_collide():
    ApplicationTracker(DbApplicationStore(ALICE)).add_application(_record("same", "AliceCo"))
    ApplicationTracker(DbApplicationStore(BOB)).add_application(_record("same", "BobCo"))

    ApplicationTracker(DbApplicationStore(ALICE)).update_status("same", "applied")

    assert ApplicationTracker(DbApplicationStore(BOB)).find_application("same")["status"] == "interested"
    assert ApplicationTracker(DbApplicationStore(ALICE)).find_application("same")["status"] == "applied"


def test_account_with_no_data_sees_empty_lists():
    assert ApplicationTracker(DbApplicationStore("nobody@example.com")).list_applications() == []
    assert profile_names("nobody@example.com") == []
    assert load_latest_profile("nobody@example.com") is None


def test_profiles_and_saved_jobs_are_per_account():
    save_profile(ALICE, "main", {"contact": {"name": "Alice"}})
    save_job(BOB, "BobCo", "Intern")

    assert profile_names(BOB) == []
    assert load_latest_profile(BOB) is None
    assert list_saved_jobs(ALICE) == []
    assert [job["company"] for job in list_saved_jobs(BOB)] == ["BobCo"]


def test_memory_search_only_returns_the_asking_accounts_records(tmp_path):
    alice_report = tmp_path / "alice.md"
    bob_report = tmp_path / "bob.md"
    alice_report.write_text("Computer vision pipeline project", encoding="utf-8")
    bob_report.write_text("Computer vision research project", encoding="utf-8")
    ApplicationTracker(DbApplicationStore(ALICE)).add_application(
        {**_record("a-1", "AliceCo"), "match_report_path": str(alice_report)})
    ApplicationTracker(DbApplicationStore(BOB)).add_application(
        {**_record("b-1", "BobCo"), "match_report_path": str(bob_report)})

    result = run_application_memory_query(
        query="vision",
        retrieval_mode="keyword",
        app_tracker_path=DbApplicationStore(ALICE),
        use_mock_llm=True,
        verbose=False,
        top_k=5,
    )

    returned_ids = {item["application_id"] for item in result["retrieved_results"]}
    assert returned_ids == {"a-1"}


def test_memory_collections_differ_between_accounts():
    _, alice_key = _resolve_source(DbApplicationStore(ALICE))
    _, bob_key = _resolve_source(DbApplicationStore(BOB))

    assert alice_key and bob_key and alice_key != bob_key
