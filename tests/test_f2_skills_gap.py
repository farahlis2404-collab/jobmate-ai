"""F2 skills gap: counts missing skills across an account's completed analyses. No AI call."""

import json

import pytest
from streamlit.testing.v1 import AppTest

from src.services import analysis_history as history
from src.tools.skills_gap import skills_gap


def _run(company: str, role: str, required: list[str], preferred: list[str], status: str = "completed") -> dict:
    return {
        "status": status,
        "parsed_jd_json": json.dumps({"company": company, "role": role}),
        "match_result_json": json.dumps({"missing_required_skills": required,
                                         "missing_preferred_skills": preferred}),
    }


def test_each_job_counts_once_even_when_analysed_twice():
    runs = [_run("Acme", "Analyst", ["SQL"], []), _run("Acme", "Analyst", ["SQL"], [])]

    rows = skills_gap(runs)

    assert rows == [{"skill": "SQL", "kind": "required", "jobs": 1, "job_titles": ["Acme - Analyst"]}]


def test_counts_jobs_and_lists_them_most_frequent_first():
    runs = [_run("Acme", "Analyst", ["SQL", "Docker"], []),
            _run("Beta", "Engineer", ["SQL"], []),
            _run("Gamma", "Designer", ["Docker", "SQL"], [])]

    rows = skills_gap(runs)

    assert [(row["skill"], row["jobs"]) for row in rows] == [("SQL", 3), ("Docker", 2)]
    assert rows[0]["job_titles"] == ["Acme - Analyst", "Beta - Engineer", "Gamma - Designer"]


def test_required_and_preferred_gaps_are_separate_rows():
    runs = [_run("Acme", "Analyst", ["Python"], []), _run("Beta", "Engineer", [], ["Python"])]

    kinds = {(row["skill"], row["kind"]) for row in skills_gap(runs)}

    assert kinds == {("Python", "required"), ("Python", "preferred")}


def test_skill_names_are_matched_ignoring_case_and_spacing():
    runs = [_run("Acme", "Analyst", ["SQL"], []), _run("Beta", "Engineer", [" sql "], [])]

    rows = skills_gap(runs)

    assert len(rows) == 1
    assert rows[0]["jobs"] == 2


def test_no_runs_give_no_rows():
    assert skills_gap([]) == []


def test_owner_sees_only_their_own_completed_gaps(tmp_path, monkeypatch):
    from src.services.analysis_history import record_run
    from src.tools.skills_gap import skills_for_owner

    url = f"sqlite:///{(tmp_path / 'skills.db').as_posix()}"
    monkeypatch.setenv("JOBMATE_DB_URL", url)
    for owner, company in [("alice@example.com", "Acme"), ("bob@example.com", "Beta")]:
        record_run(owner, {"input_hash": "s" * 64, "status": "completed", "match_score": 40.0,
                           "parsed_jd_json": json.dumps({"company": company, "role": "Analyst"}),
                           "match_result_json": json.dumps({"missing_required_skills": ["Rust"]}),
                           "match_report_md": "r", "options_json": "{}", "error": ""}, database_url=url)
    record_run("alice@example.com", {"input_hash": "t" * 64, "status": "failed", "match_score": None,
                                     "parsed_jd_json": "{}", "match_result_json": "{}",
                                     "match_report_md": "", "options_json": "{}", "error": "x"},
               database_url=url)

    rows = skills_for_owner("alice@example.com", database_url=url)

    assert [(row["skill"], row["jobs"], row["job_titles"]) for row in rows] == [("Rust", 1, ["Acme - Analyst"])]


def _render_skills(owner_email: str) -> None:
    from src.ui.skills_gap_view import render_skills_gap
    render_skills_gap(owner_email)


def test_skills_page_shows_empty_state_for_a_new_account(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBMATE_DB_URL", f"sqlite:///{(tmp_path / 'empty.db').as_posix()}")

    app = AppTest.from_function(_render_skills, args=("new@example.com",)).run()

    assert not app.exception
    assert any("No analyses yet" in element.value for element in app.info)
    assert len(app.get("dataframe")) == 0
