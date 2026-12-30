import json

from src.workflows.job_analysis_workflow import run_job_analysis

SAMPLE_JD = "data/sample_jd.txt"
SAMPLE_PROFILE = "data/candidate_profile.example.json"


def _run(tmp_path, **overrides):
    options = {
        "jd_path": SAMPLE_JD,
        "profile_path": SAMPLE_PROFILE,
        "parsed_jd_output_path": str(tmp_path / "parsed_jd.json"),
        "match_result_output_path": str(tmp_path / "match_result.json"),
        "match_report_output_path": str(tmp_path / "match_report.md"),
        "app_tracker_path": str(tmp_path / "applications.json"),
        "use_mock_llm": True,
        "verbose": False,
        **overrides,
    }
    return run_job_analysis(**options)


def test_mock_run_writes_match_report_and_returns_match_result(tmp_path):
    result = _run(tmp_path)

    assert (tmp_path / "match_report.md").is_file()
    assert result["match_report_path"] == str(tmp_path / "match_report.md")
    assert result["parsed_jd"] is not None
    assert result["match_result"] is not None


def test_saving_the_application_adds_one_record_to_the_tracker(tmp_path):
    result = _run(tmp_path, save_application=True)

    records = json.loads((tmp_path / "applications.json").read_text(encoding="utf-8"))
    assert [record["id"] for record in records] == [result["application_id"]]
    assert records[0]["status"] == "interested"


def test_without_save_flag_the_tracker_is_not_created(tmp_path):
    _run(tmp_path, save_application=False)

    assert not (tmp_path / "applications.json").exists()


def test_optional_materials_are_only_returned_when_requested(tmp_path):
    result = _run(tmp_path, generate_cover_letter=False, generate_linkedin_message=False)

    assert result["cover_letter_path"] is None
    assert result["linkedin_message_path"] is None
    assert result["resume_bullets_path"] is None
