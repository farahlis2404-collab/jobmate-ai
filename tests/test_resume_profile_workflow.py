import json

from src.tools.contact_details import CONTACT_KEY
from src.workflows.resume_profile_workflow import run_resume_profile_workflow

RESUME_TEXT = (
    "Nur Farah Alisa\n"
    "Email: farah.example@example.com\n"
    "Phone: +60 12-345 6789\n"
    "Skills: Python, SQL, computer vision\n"
    "Projects: JobMate AI, a job application assistant\n"
)


def test_mock_run_writes_profile_json_with_contact_details(tmp_path):
    resume_path = tmp_path / "resume.txt"
    resume_path.write_text(RESUME_TEXT, encoding="utf-8")
    output_path = tmp_path / "profile.json"

    result = run_resume_profile_workflow(
        resume_path=str(resume_path),
        output_profile_path=str(output_path),
        use_mock_llm=True,
    )

    saved = json.loads(output_path.read_text(encoding="utf-8"))
    assert result["profile_path"] == str(output_path)
    assert saved == result["profile"]
    assert saved[CONTACT_KEY]["email"] == "farah.example@example.com"


def test_preview_is_the_start_of_the_resume_text(tmp_path):
    resume_path = tmp_path / "resume.txt"
    resume_path.write_text(RESUME_TEXT, encoding="utf-8")

    result = run_resume_profile_workflow(
        resume_path=str(resume_path),
        output_profile_path=str(tmp_path / "profile.json"),
        use_mock_llm=True,
    )

    assert result["resume_text_preview"] == RESUME_TEXT[:1000]
