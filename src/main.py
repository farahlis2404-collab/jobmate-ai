from src.workflows.job_analysis_workflow import run_job_analysis

DEFAULT_JD_PATH = "data/sample_jd.txt"
DEFAULT_PROFILE_PATH = "data/candidate_profile.example.json"
DEFAULT_TRACKER_PATH = "data/applications.json"
OUTPUT_DIR = "outputs"


def main() -> None:
    run_job_analysis(
        jd_path=DEFAULT_JD_PATH,
        profile_path=DEFAULT_PROFILE_PATH,
        parsed_jd_output_path=f"{OUTPUT_DIR}/parsed_jd.json",
        match_result_output_path=f"{OUTPUT_DIR}/match_result.json",
        match_report_output_path=f"{OUTPUT_DIR}/match_report.md",
        cover_letter_output_path=f"{OUTPUT_DIR}/cover_letter.md",
        linkedin_message_output_path=f"{OUTPUT_DIR}/linkedin_message.md",
        app_tracker_path=DEFAULT_TRACKER_PATH,
        app_status="interested",
        app_notes="",
        use_mock_llm=True,
        generate_cover_letter=False,
        generate_linkedin_message=False,
        save_application=False,
        verbose=True,
    )


if __name__ == "__main__":
    main()
