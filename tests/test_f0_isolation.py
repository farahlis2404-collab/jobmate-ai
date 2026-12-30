"""F0 regression tests: one account's files, indexes and uploads are never used by another account.

Every test writes only to pytest's temporary folders. The real data/ and outputs/ folders are not touched.
"""

import json
from pathlib import Path

from src.db.stores import DbApplicationStore
from src.tools.application_tracker import ApplicationTracker
from src.tools.embedding_application_retriever import EmbeddingApplicationRetriever
from src.tools.chroma_application_retriever import ChromaApplicationRetriever, build_chroma_collection_name
from src.tools.owner_paths import owner_key, owner_output_dir, owner_upload_dir, pasted_jd_path
from src.ui import insights_view
from src.ui.job_finder import save_pasted_jd
from src.utils.embedding_client import MockEmbeddingClient
from src.workflows.application_memory_workflow import run_application_memory_query
from src.workflows.job_analysis_workflow import DEFAULT_APPLICATION_OUTPUT_ROOT, run_job_analysis

ALICE = "alice-f0@example.com"
BOB = "bob-f0@example.com"
SAMPLE_JD = str(Path("data/sample_jd.txt").resolve())
SAMPLE_PROFILE = str(Path("data/candidate_profile.example.json").resolve())


def _analyse(output_dir: str) -> dict:
    return run_job_analysis(
        jd_path=SAMPLE_JD,
        profile_path=SAMPLE_PROFILE,
        output_dir=output_dir,
        use_mock_llm=True,
        verbose=False,
    )


def _foreign_index_item(text: str = "AliceOnlyCo Secret Role") -> dict:
    """One entry in the shared index file, as another account's data would appear there."""
    client = MockEmbeddingClient()
    return {
        "application_id": "alice-only-1",
        "company": "AliceOnlyCo",
        "role": "Secret Role",
        "status": "applied",
        "match_score": 0.5,
        "text": text,
        "embedding": client.embed_text(text),
    }


def _record(app_id: str, company: str) -> dict:
    return {
        "id": app_id,
        "company": company,
        "role": "Analyst",
        "status": "applied",
        "match_score": 0.5,
        "notes": [],
        "created_at": "2026-12-01 10:00:00",
        "updated_at": "2026-12-01 10:00:00",
    }


# ---- G1: analysis outputs ----------------------------------------------------

def test_two_accounts_analysing_the_same_posting_never_overwrite_each_others_files(tmp_path):
    alice_dir = owner_output_dir(ALICE, root=tmp_path / "outputs")
    bob_dir = owner_output_dir(BOB, root=tmp_path / "outputs")
    first = _analyse(alice_dir)
    alice_report = Path(first["match_report_path"])
    alice_report.write_text("ALICE'S REPORT", encoding="utf-8")

    second = _analyse(bob_dir)

    assert first["application_id"] == second["application_id"]
    assert second["match_report_path"] != first["match_report_path"]
    assert alice_report.read_text(encoding="utf-8") == "ALICE'S REPORT"
    assert Path(second["match_report_path"]).is_file()


def test_each_account_analysis_is_written_under_its_own_folder(tmp_path):
    result = _analyse(owner_output_dir(ALICE, root=tmp_path / "outputs"))

    assert owner_key(ALICE) in result["match_report_path"]
    assert owner_key(BOB) not in result["match_report_path"]


def test_the_single_user_default_output_folder_is_unchanged():
    assert DEFAULT_APPLICATION_OUTPUT_ROOT == "outputs/applications"


def test_insights_only_read_the_signed_in_accounts_match_reports(tmp_path, monkeypatch):
    alice_dir = Path(owner_output_dir(ALICE, root=tmp_path))
    bob_dir = Path(owner_output_dir(BOB, root=tmp_path))
    for folder, text in ((alice_dir, "Gap: Kubernetes"), (bob_dir, "Gap: Other account skill")):
        (folder / "job-1").mkdir(parents=True)
        (folder / "job-1" / "match_report.md").write_text(text, encoding="utf-8")
    seen_texts = []
    monkeypatch.setattr(
        insights_view, "recurring_gaps", lambda texts, top: seen_texts.append(list(texts)) or []
    )

    insights_view._repeated_gap_rows(alice_dir)

    assert seen_texts == [["Gap: Kubernetes"]]


# ---- G3: uploaded and pasted job text ----------------------------------------

def test_pasted_job_text_is_kept_in_each_accounts_own_file(tmp_path):
    alice_path = save_pasted_jd(ALICE, "Alice's posting", root=tmp_path)
    bob_path = save_pasted_jd(BOB, "Bob's posting", root=tmp_path)

    assert alice_path != bob_path
    assert Path(alice_path).read_text(encoding="utf-8") == "Alice's posting"
    assert Path(bob_path).read_text(encoding="utf-8") == "Bob's posting"


def test_pasted_job_path_is_not_the_old_shared_file(tmp_path):
    assert pasted_jd_path(ALICE, root=tmp_path) != tmp_path / "pasted_jd.txt"
    assert owner_key(ALICE) in str(pasted_jd_path(ALICE, root=tmp_path))


def test_uploaded_resumes_and_agent_jds_have_separate_folders(tmp_path):
    assert owner_upload_dir(ALICE, "resumes", root=tmp_path) != owner_upload_dir(BOB, "resumes", root=tmp_path)
    assert owner_upload_dir(ALICE, root=tmp_path) != owner_upload_dir(BOB, root=tmp_path)


# ---- G2: embedding retrieval reads only its own account's records -------------

def test_embedding_retrieval_never_reads_or_rewrites_the_shared_index(tmp_path, monkeypatch):
    shared_index = tmp_path / "application_embeddings.json"
    shared_index.write_text(json.dumps([_foreign_index_item()]), encoding="utf-8")
    before = shared_index.read_bytes()
    client = MockEmbeddingClient()
    retriever = EmbeddingApplicationRetriever(embedding_client=client, embedding_index_path=str(shared_index))
    retriever.load_records([])  # Bob has no applications

    def load_must_not_run():
        raise AssertionError("retrieve() must not read the shared index file")

    monkeypatch.setattr(retriever, "load_embedding_index", load_must_not_run)

    assert retriever.retrieve("secret role", top_k=3) == []
    assert shared_index.read_bytes() == before


def test_embedding_search_for_an_empty_account_finds_nothing_even_when_the_shared_index_has_data(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    Path("data").mkdir()
    Path("data/application_embeddings.json").write_text(
        json.dumps([_foreign_index_item()]), encoding="utf-8"
    )

    result = run_application_memory_query(
        "secret role",
        app_tracker_path=DbApplicationStore(BOB),
        retrieval_mode="embedding",
        use_mock_embedding=True,
        verbose=False,
    )

    assert result["retrieved_results"] == []


def test_embedding_search_still_finds_the_accounts_own_applications():
    # No chdir: the workflow loads its prompt by a relative path. Retrieval no longer saves an index, so nothing is written to data/.
    store = DbApplicationStore(BOB)
    ApplicationTracker(store).add_application(_record("bob-1", "BobCo"))

    result = run_application_memory_query(
        "BobCo Analyst",
        app_tracker_path=store,
        retrieval_mode="embedding",
        use_mock_embedding=True,
        verbose=False,
    )

    assert [item["company"] for item in result["retrieved_results"]] == ["BobCo"]


# ---- G2: Chroma collections per account and no stale vectors -----------------

def _chroma_for(tmp_path: Path, owner: str, records: list[dict]) -> ChromaApplicationRetriever:
    client = MockEmbeddingClient()
    collection_name = build_chroma_collection_name(
        base_name=f"appmem_{owner_key(owner)}",
        provider=client.provider,
        model_name=client.model_name,
        embedding_dim=client.dimension,
    )
    retriever = ChromaApplicationRetriever(
        embedding_client=client,
        app_tracker_path=str(tmp_path / "unused.json"),
        chroma_path=str(tmp_path / "chroma"),
        collection_name=collection_name,
    )
    retriever.load_records(records)
    retriever.build_documents()
    retriever.build_embedding_index()
    return retriever


def test_chroma_search_for_an_empty_account_never_returns_another_accounts_vectors(tmp_path):
    _chroma_for(tmp_path, ALICE, [_record("alice-1", "AliceOnlyCo")])
    bob = _chroma_for(tmp_path, BOB, [])

    assert bob.retrieve("AliceOnlyCo", top_k=5) == []


def test_chroma_search_keeps_the_accounts_own_applications(tmp_path):
    alice = _chroma_for(tmp_path, ALICE, [_record("alice-1", "AliceOnlyCo")])

    assert [item["application_id"] for item in alice.retrieve("AliceOnlyCo", top_k=5)] == ["alice-1"]


def test_chroma_index_drops_applications_that_were_deleted(tmp_path):
    _chroma_for(tmp_path, ALICE, [_record("keep-1", "KeepCo"), _record("gone-1", "GoneCo")])

    alice = _chroma_for(tmp_path, ALICE, [_record("keep-1", "KeepCo")])

    assert [item["application_id"] for item in alice.retrieve("GoneCo", top_k=5)] == ["keep-1"]


def test_chroma_index_is_empty_once_every_application_is_deleted(tmp_path):
    _chroma_for(tmp_path, ALICE, [_record("gone-1", "GoneCo")])

    alice = _chroma_for(tmp_path, ALICE, [])

    assert alice.retrieve("GoneCo", top_k=5) == []
