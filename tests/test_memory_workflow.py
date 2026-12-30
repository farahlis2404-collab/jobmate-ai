import pytest

from src.db.stores import DbApplicationStore
from src.tools.application_tracker import ApplicationTracker
from src.workflows.application_memory_workflow import _resolve_source, run_application_memory_query

ALICE = "alice@example.com"
BOB = "bob@example.com"
NO_RESULTS_ANSWER = "No relevant application records were found for this query."


def _record(app_id, company):
    return {
        "id": app_id,
        "company": company,
        "role": "AI Intern",
        "status": "applied",
        "match_score": 0.7,
        "notes": ["computer vision"],
        "created_at": "2026-12-01 10:00:00",
        "updated_at": "2026-12-01 10:00:00",
    }


def test_store_source_gives_records_and_a_per_owner_key():
    ApplicationTracker(DbApplicationStore(ALICE)).add_application(_record("a-1", "AliceCo"))

    records, owner_key = _resolve_source(DbApplicationStore(ALICE))

    assert [record["id"] for record in records] == ["a-1"]
    assert owner_key != _resolve_source(DbApplicationStore(BOB))[1]


def test_file_path_source_has_no_records_and_no_owner_key():
    assert _resolve_source("data/applications.json") == (None, "")


def test_unknown_retrieval_mode_is_rejected():
    with pytest.raises(ValueError, match="Unsupported retrieval_mode"):
        run_application_memory_query("anything", retrieval_mode="magic", app_tracker_path=DbApplicationStore(ALICE))


def test_empty_account_gets_the_no_results_answer_without_calling_the_model():
    result = run_application_memory_query(
        "computer vision",
        app_tracker_path=DbApplicationStore(ALICE),
        retrieval_mode="keyword",
        verbose=False,
    )

    assert result["retrieved_results"] == []
    assert result["answer"] == NO_RESULTS_ANSWER


def test_embedding_mode_with_mock_embeddings_runs_end_to_end():
    # Regression: this mode used to raise NameError because retrieval sat inside the OpenAI branch.
    ApplicationTracker(DbApplicationStore(ALICE)).add_application(_record("a-1", "AliceCo"))

    result = run_application_memory_query(
        "computer vision",
        app_tracker_path=DbApplicationStore(ALICE),
        retrieval_mode="embedding",
        use_mock_embedding=True,
        use_mock_llm=True,
        verbose=False,
    )

    assert len(result["retrieved_results"]) == 1
    assert isinstance(result["answer"], str) and result["answer"]


def test_embedding_search_never_returns_another_accounts_applications():
    ApplicationTracker(DbApplicationStore(ALICE)).add_application(_record("a-1", "AliceCo"))

    result = run_application_memory_query(
        "computer vision",
        app_tracker_path=DbApplicationStore(BOB),
        retrieval_mode="embedding",
        use_mock_embedding=True,
        use_mock_llm=True,
        verbose=False,
    )

    assert result["retrieved_results"] == []
    assert result["answer"] == NO_RESULTS_ANSWER
