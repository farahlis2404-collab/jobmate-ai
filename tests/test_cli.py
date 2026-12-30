import inspect
import json

import pytest
from typer.testing import CliRunner

from src import cli
from src.workflows.job_analysis_workflow import run_job_analysis

runner = CliRunner()


def _write_tracker(tmp_path, records):
    path = tmp_path / "applications.json"
    path.write_text(json.dumps(records), encoding="utf-8")
    return str(path)


def _record(app_id, company, status="applied"):
    return {
        "id": app_id,
        "company": company,
        "role": "Analyst",
        "status": status,
        "match_score": 0.61,
        "notes": [],
        "created_at": "2026-12-01 10:00:00",
        "updated_at": "2026-12-01 10:00:00",
    }


@pytest.fixture(autouse=True)
def no_dotenv(monkeypatch):
    """The agent command loads .env; keep real keys out of the test process."""
    monkeypatch.setattr(cli, "load_dotenv", lambda: None)


def test_list_applications_reports_when_the_tracker_is_empty(tmp_path):
    result = runner.invoke(cli.app, ["list-applications", "--app-tracker-path", str(tmp_path / "none.json")])

    assert result.exit_code == 0
    assert "No applications found." in result.output


def test_list_applications_shows_each_tracked_application(tmp_path):
    path = _write_tracker(tmp_path, [_record("a-1", "CliCo"), _record("a-2", "OtherCo", "offer")])

    result = runner.invoke(cli.app, ["list-applications", "--app-tracker-path", path])

    assert result.exit_code == 0
    assert "CliCo" in result.output
    assert "OtherCo" in result.output
    assert "offer" in result.output


def test_update_status_saves_a_valid_status(tmp_path):
    path = _write_tracker(tmp_path, [_record("a-1", "CliCo")])

    result = runner.invoke(cli.app, ["update-status", "a-1", "applied", "--app-tracker-path", path])

    assert result.exit_code == 0
    assert "Application after update" in result.output
    assert json.loads((tmp_path / "applications.json").read_text(encoding="utf-8"))[0]["status"] == "applied"


def test_update_status_rejects_an_unknown_status_and_changes_nothing(tmp_path):
    path = _write_tracker(tmp_path, [_record("a-1", "CliCo")])

    result = runner.invoke(cli.app, ["update-status", "a-1", "dreaming", "--app-tracker-path", path])

    assert result.exit_code == 0
    assert "Invalid status" in result.output
    assert json.loads((tmp_path / "applications.json").read_text(encoding="utf-8"))[0]["status"] == "applied"


def test_search_applications_says_when_nothing_matches(tmp_path):
    path = _write_tracker(tmp_path, [])

    result = runner.invoke(cli.app, ["search-applications", "computer vision", "--app-tracker-path", path])

    assert result.exit_code == 0
    assert "No relevant applications found." in result.output


def test_analyze_passes_every_option_to_the_workflow_in_the_right_slot(monkeypatch):
    # cli.analyze calls the workflow positionally, so bind the arguments to the real signature
    # to check each option lands on the intended parameter.
    captured = {}
    signature = inspect.signature(run_job_analysis)

    def fake_analysis(*args, **kwargs):
        captured.update(signature.bind(*args, **kwargs).arguments)
        return {}

    monkeypatch.setattr(cli, "run_job_analysis", fake_analysis)

    result = runner.invoke(cli.app, [
        "analyze",
        "--jd-path", "data/sample_jd.txt",
        "--save-application",
        "--generate-cover-letter",
        "--app-status", "interested",
    ])

    assert result.exit_code == 0
    assert captured["jd_path"] == "data/sample_jd.txt"
    assert captured["save_application"] is True
    assert captured["generate_cover_letter"] is True
    assert captured["generate_linkedin_message"] is False
    assert captured["use_mock_llm"] is True
    assert captured["app_status"] == "interested"
    assert captured["app_tracker_path"] == "data/applications.json"


def test_ask_memory_prints_the_answer(monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "run_application_memory_query", lambda **kwargs: {"answer": "Your OCR work is closest."})
    path = _write_tracker(tmp_path, [])

    result = runner.invoke(cli.app, ["ask-memory", "vision", "--app-tracker-path", path])

    assert result.exit_code == 0
    assert "Your OCR work is closest." in result.output


def test_agent_command_prints_final_answer_and_trace(monkeypatch):
    captured = {}

    def fake_react(**kwargs):
        captured.update(kwargs)
        return {
            "final_answer": "Strong fit overall.",
            "observations": [{"action": "analyze_job", "thought": "start", "observation": {"match_score": 0.7}}],
        }

    monkeypatch.setattr(cli, "run_react_workflow", fake_react)

    result = runner.invoke(cli.app, [
        "agent", "Analyze the sample job",
        "--use-mock-llm",
        "--reflection-model-name", "test-model",
        "--reflection-provider", "openai",
    ])

    assert result.exit_code == 0
    assert "Strong fit overall." in result.output
    assert "analyze_job" in result.output
    assert captured["reflection_model_name"] == "test-model"
    assert captured["provider"] == "openai"
    assert captured["use_mock_llm"] is True


def test_parse_resume_writes_profile_with_mock_llm(tmp_path):
    resume = tmp_path / "resume.txt"
    resume.write_text(
        "Nur Farah Alisa\nEmail: farah.example@example.com\nPhone: +60 12-345 6789\n"
        "Skills: Python, SQL, computer vision\nProjects: JobMate AI, a job application assistant\n" * 2,
        encoding="utf-8",
    )
    output = tmp_path / "profile.json"

    result = runner.invoke(cli.app, ["parse-resume", str(resume), "--output-profile-path", str(output)])

    assert result.exit_code == 0
    assert "Profile saved to" in result.output
    assert output.is_file()
