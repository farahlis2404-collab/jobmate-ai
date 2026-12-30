from pathlib import Path
from types import SimpleNamespace

from streamlit.testing.v1 import AppTest

from src.auth.users import create_account
from src.ui.job_finder import (
    DEFAULT_JD_PATH,
    MAX_RECENT_ANALYSES,
    add_recent_entry,
    build_recent_entry,
    jd_preview_items,
)

SAMPLE_POST = """Data Analyst
Company: Acme Analytics
Requirements:
- SQL
- Python
- Power BI
"""


def test_preview_reports_role_company_and_skill_count():
    # Arrange / Act
    items = dict(jd_preview_items(SAMPLE_POST))

    # Assert
    assert items["Role"] == "Data Analyst"
    assert items["Company"] == "Acme Analytics"
    assert int(items["Required skills"]) >= 1


def test_preview_hides_fields_the_parser_could_not_find():
    long_sentence = (
        "We are looking for someone who enjoys working with people across many "
        "different teams and projects every single week."
    )

    items = dict(jd_preview_items(long_sentence))

    assert items["Role"] == ""
    assert items["Company"] == ""


def test_build_recent_entry_converts_score_to_percent():
    result = {
        "parsed_jd": SimpleNamespace(role="Data Analyst", company="Acme"),
        "match_result": SimpleNamespace(match_score=0.734),
    }

    entry = build_recent_entry(result, "post text")

    assert entry == {"role": "Data Analyst", "company": "Acme", "percent": 73, "text": "post text"}


def test_recent_list_is_newest_first_and_capped():
    recent: list[dict] = []
    for number in range(MAX_RECENT_ANALYSES + 2):
        recent = add_recent_entry(recent, {"role": str(number)})

    assert [entry["role"] for entry in recent] == ["4", "3", "2"]


APP_PATH = str(Path(__file__).resolve().parents[1] / "src" / "ui" / "streamlit_app.py")


def test_try_sample_job_fills_the_paste_box(tmp_path, monkeypatch):
    users_path = tmp_path / "users.json"
    monkeypatch.setenv("JOBMATE_DB_URL", f"sqlite:///{users_path.as_posix()}")
    create_account("tester@example.com", "correct-horse-battery")
    at = AppTest.from_file(APP_PATH, default_timeout=120).run()
    next(b for b in at.button if b.label == "Get started").click().run()
    next(b for b in at.button if b.label == "Log in instead").click().run()
    at.text_input(key="login_email").input("tester@example.com")
    at.text_input(key="login_password").input("correct-horse-battery")
    at.button(key="auth_submit").click().run()

    at.button(key="nav_1").click().run()  # index 1 is Job Finder in the sidebar rail
    next(b for b in at.button if b.label == "Try a sample job").click().run()

    assert len(at.exception) == 0
    expected = Path(DEFAULT_JD_PATH).read_text(encoding="utf-8")
    assert at.text_area(key="jf_jd_text").value == expected


def test_add_recent_entry_does_not_mutate_the_original_list():
    original = [{"role": "old"}]

    updated = add_recent_entry(original, {"role": "new"})

    assert original == [{"role": "old"}]
    assert updated[0] == {"role": "new"}
