"""F2b storage: schema 4 adds one nullable column; breakdowns are stored with each run and read back per owner."""

import json
import sqlite3

import pytest
from sqlalchemy import inspect, text

from src.db import database
from src.db.database import SCHEMA_VERSION, get_engine, init_db, schema_version, session_scope
from src.services import analysis_history as history
from src.workflows.job_analysis_workflow import run_job_analysis

SAMPLE_PROFILE = "data/candidate_profile.example.json"
SAMPLE_JD = "data/sample_jd.txt"


@pytest.fixture
def database_url(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'f2b.db').as_posix()}"
    monkeypatch.setenv("JOBMATE_DB_URL", url)
    database.dispose_engines()
    yield url
    database.dispose_engines()


def _run(**overrides) -> dict:
    return {"input_hash": "b" * 64, "status": "completed", "match_score": 50.0,
            "parsed_jd_json": "{}", "match_result_json": "{}", "match_report_md": "r",
            "options_json": "{}", "error": "", **overrides}


def test_schema_version_is_5_and_fresh_database_has_the_column(database_url):
    init_db(database_url)

    assert SCHEMA_VERSION == 5
    assert schema_version(database_url) == 5
    columns = {column["name"] for column in inspect(get_engine(database_url)).get_columns("analysis_runs")}
    assert "skill_breakdown_json" in columns


def test_upgrade_from_v3_adds_the_column_and_keeps_existing_runs(database_url, tmp_path):
    init_db(database_url)
    history.record_run("alice@example.com", _run(), database_url=database_url)
    with session_scope(database_url) as session:
        session.execute(text("ALTER TABLE analysis_runs DROP COLUMN skill_breakdown_json"))
        session.execute(text("UPDATE schema_version SET version = 3"))

    report = init_db(database_url)

    assert report["migrated_from"] == 3
    runs = history.runs_for("alice@example.com", database_url=database_url)
    assert len(runs) == 1
    assert runs[0]["skill_breakdown_json"] is None
    assert runs[0]["match_report_md"] == "r"


def test_breakdown_is_stored_with_the_run_and_read_back(database_url):
    breakdown = json.dumps({"matched": [], "partial": [], "missing": [], "unclassified": []})
    history.record_run("alice@example.com", _run(skill_breakdown_json=breakdown), database_url=database_url)

    assert history.runs_for("alice@example.com", database_url=database_url)[0]["skill_breakdown_json"] == breakdown


def test_run_without_breakdown_reads_back_as_none(database_url):
    history.record_run("alice@example.com", _run(), database_url=database_url)

    assert history.runs_for("alice@example.com", database_url=database_url)[0]["skill_breakdown_json"] is None


def test_other_account_cannot_read_a_breakdown(database_url):
    breakdown = json.dumps({"matched": [{"skill": "Rust"}], "partial": [], "missing": [], "unclassified": []})
    history.record_run("alice@example.com", _run(skill_breakdown_json=breakdown), database_url=database_url)

    assert history.runs_for("bob@example.com", database_url=database_url) == []


def test_completed_analysis_stores_its_breakdown(tmp_path, database_url):
    run_job_analysis(jd_path=SAMPLE_JD, profile_path=SAMPLE_PROFILE, output_dir=str(tmp_path / "out"),
                     verbose=False, owner_email="alice@example.com")

    stored = json.loads(history.runs_for("alice@example.com", database_url=database_url)[0]["skill_breakdown_json"])

    assert sorted(item["skill"] for item in stored["matched"]) == sorted([
        "Python", "Machine Learning", "Computer Vision", "Image Processing", "Deep Learning",
        "PyTorch", "OpenCV", "LLM", "AI Agents",
    ])
    assert [item["skill"] for item in stored["partial"]] == ["Data Preprocessing"]


def test_failed_analysis_stores_no_breakdown(tmp_path, database_url):
    with pytest.raises(FileNotFoundError):
        run_job_analysis(jd_path=str(tmp_path / "missing.txt"), profile_path=SAMPLE_PROFILE,
                         output_dir=str(tmp_path / "out"), verbose=False, owner_email="alice@example.com")

    assert history.runs_for("alice@example.com", database_url=database_url)[0]["skill_breakdown_json"] is None
