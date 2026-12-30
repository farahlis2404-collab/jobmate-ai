"""Job Finder tests: helper logic, score display, cover letter exports and the page flow.

The analysis workflow is replaced with a fake, so no test calls an LLM or embedding API.
"""

from pathlib import Path
from types import SimpleNamespace

from streamlit.testing.v1 import AppTest

from src.ui import job_finder as jf
from src.ui import page_views as pv

OWNER = "finder-owner@example.com"
SAMPLE_JD_TEXT = Path("data/sample_jd.txt").read_text(encoding="utf-8")


def _fake_result(score: float = 0.82) -> dict:
    parsed = SimpleNamespace(
        company="AcmeCo",
        role="Data Analyst",
        employment_type="Full-time",
        location="Kuala Lumpur",
        required_skills=["Python", "SQL"],
    )
    match = SimpleNamespace(
        match_score=score,
        strengths=["Python"],
        gaps=["Spark"],
        matched_required_skills=["Python"],
        missing_required_skills=["Spark"],
        positioning_summary="Strong adjacent fit.",
    )
    return {
        "parsed_jd": parsed,
        "match_result": match,
        "match_report_path": "outputs/acmeco/match_report.md",
        "cover_letter_path": None,
        "linkedin_message_path": None,
        "resume_bullets_path": None,
        "application_id": "acmeco-data-analyst-1",
    }


def _run_finder(email: str = OWNER) -> AppTest:
    source = (
        "import streamlit as st\n"
        "import src.ui.page_views as pv\n"
        f"st.session_state['signed_in_email'] = {email!r}\n"
        "pv.page_job_finder()\n"
    )
    app = AppTest.from_string(source, default_timeout=90)
    app.run()
    return app


def _button(app: AppTest, label: str):
    return next(button for button in app.button if button.label == label)


# ---- helper logic -------------------------------------------------------------

def test_profile_file_names_become_readable_labels():
    assert jf.profile_display_name("outputs/default-profile.json") == "Default profile"
    assert jf.profile_display_name("my_resume_profile.json") == "My resume profile"


def test_recent_list_keeps_only_the_newest_three_entries():
    recent = []
    for index in range(5):
        recent = jf.add_recent_entry(recent, {"role": f"role-{index}"})

    assert [entry["role"] for entry in recent] == ["role-4", "role-3", "role-2"]


def test_recent_entry_clamps_scores_to_a_percentage():
    assert jf.build_recent_entry(_fake_result(score=1.7), "jd")["percent"] == 100
    assert jf.build_recent_entry(_fake_result(score=-0.3), "jd")["percent"] == 0
    assert jf.build_recent_entry(_fake_result(score=0.826), "jd")["percent"] == 83


def test_score_tone_uses_the_strong_and_fair_thresholds():
    assert jf._score_tone(jf.SCORE_STRONG_THRESHOLD) == "strong"
    assert jf._score_tone(jf.SCORE_FAIR_THRESHOLD) == "fair"
    assert jf._score_tone(jf.SCORE_FAIR_THRESHOLD - 1) == "weak"


def test_score_ring_shows_the_clamped_percentage_and_tone():
    html = jf._score_ring_html(1.4)

    assert "100%" in html
    assert "jm-ring-strong" in html


def test_chips_escape_user_text_and_fill_empty_values():
    html = jf._chips_html([("Company", "<script>x</script>"), ("Location", "")])

    assert "&lt;script&gt;" in html
    assert "<script>" not in html
    assert "Not specified" in html


def test_search_link_escapes_the_url_and_adds_the_logo():
    html = jf._search_link_html("Search LinkedIn", 'https://example.com/?q="a"')

    assert "&quot;a&quot;" in html
    assert 'target="_blank"' in html
    assert "#0A66C2" in html


def test_cover_letter_exports_sit_next_to_the_markdown():
    paths = jf._cover_letter_export_paths("outputs/acme/cover_letter.md")

    assert paths["docx"] == Path("outputs/acme/cover_letter.docx")
    assert paths["pdf"] == Path("outputs/acme/cover_letter.pdf")


def test_cover_letter_export_writes_real_word_and_pdf_files(tmp_path):
    letter = tmp_path / "cover_letter.md"
    letter.write_text("Dear hiring team,\n\nI am a strong fit for this role.", encoding="utf-8")

    exports = jf._write_cover_letter_exports(str(letter))

    assert exports["docx"].startswith(b"PK")
    assert exports["pdf"].startswith(b"%PDF")
    assert (tmp_path / "cover_letter.docx").is_file()
    assert (tmp_path / "cover_letter.pdf").is_file()


def test_jd_preview_reads_role_company_and_skill_count():
    items = dict(jf.jd_preview_items(SAMPLE_JD_TEXT))

    assert set(items) == {"Role", "Company", "Required skills"}
    assert int(items["Required skills"]) >= 0


# ---- page flow ----------------------------------------------------------------

def test_analysis_runs_on_the_sample_file_and_shows_the_result(monkeypatch):
    calls = []
    monkeypatch.setattr(pv, "run_job_analysis", lambda **kwargs: calls.append(kwargs) or _fake_result())
    monkeypatch.setattr(pv, "llm_config_problem", lambda: None)
    app = _run_finder()

    app.checkbox(key="jf_mock_llm").set_value(True).run()
    _button(app, "Analyze Job").click().run()

    assert not app.exception
    assert len(calls) == 1
    assert calls[0]["jd_path"] == jf.DEFAULT_JD_PATH
    assert calls[0]["save_application"] is True
    assert any("Job analysis completed." in success.value for success in app.success)
    assert any("Strong adjacent fit." in element.value for element in app.markdown)


def test_empty_job_path_is_refused_before_analysis(monkeypatch):
    calls = []
    monkeypatch.setattr(pv, "run_job_analysis", lambda **kwargs: calls.append(kwargs) or _fake_result())
    app = _run_finder()

    app.text_input(key="jf_jd_path").set_value("").run()
    _button(app, "Analyze Job").click().run()

    assert calls == []
    assert any("Paste a job description or enter a path" in error.value for error in app.error)


def test_live_run_without_a_key_is_refused_and_suggests_demo_mode(monkeypatch):
    calls = []
    monkeypatch.setattr(pv, "run_job_analysis", lambda **kwargs: calls.append(kwargs) or _fake_result())
    monkeypatch.setattr(pv, "llm_config_problem", lambda: "OPENAI_API_KEY is missing.")
    app = _run_finder()

    app.checkbox(key="jf_mock_llm").set_value(False).run()
    _button(app, "Analyze Job").click().run()

    assert calls == []
    assert any("Or turn on 'Use mock LLM'." in error.value for error in app.error)


def test_analysis_failure_shows_the_error_title(monkeypatch):
    def broken(**kwargs):
        raise RuntimeError("parser crashed")

    monkeypatch.setattr(pv, "run_job_analysis", broken)
    monkeypatch.setattr(pv, "llm_config_problem", lambda: None)
    app = _run_finder()

    app.checkbox(key="jf_mock_llm").set_value(True).run()
    _button(app, "Analyze Job").click().run()

    assert any(error.value == "Job analysis failed." for error in app.error)


def test_start_over_clears_the_previous_result(monkeypatch):
    monkeypatch.setattr(pv, "run_job_analysis", lambda **kwargs: _fake_result())
    monkeypatch.setattr(pv, "llm_config_problem", lambda: None)
    app = _run_finder()

    app.checkbox(key="jf_mock_llm").set_value(True).run()
    _button(app, "Analyze Job").click().run()
    assert any("Analysis result" in element.value for element in app.markdown)

    _button(app, "Start over").click().run()

    assert not any("Analysis result" in element.value for element in app.markdown)


def test_save_this_job_adds_the_analysed_posting_to_saved_jobs(monkeypatch):
    from src.services.user_library import list_saved_jobs

    monkeypatch.setattr(pv, "run_job_analysis", lambda **kwargs: _fake_result())
    monkeypatch.setattr(pv, "llm_config_problem", lambda: None)
    app = _run_finder()
    app.checkbox(key="jf_mock_llm").set_value(True).run()
    _button(app, "Analyze Job").click().run()

    _button(app, jf.SAVE_JOB_LABEL).click().run()

    saved = list_saved_jobs(OWNER)
    assert [(job["company"], job["role"]) for job in saved] == [("AcmeCo", "Data Analyst")]
    assert saved[0]["jd_text"] == SAMPLE_JD_TEXT
    assert any("Saved Data Analyst at AcmeCo." in success.value for success in app.success)


def test_save_this_job_asks_before_saving_a_possible_duplicate(monkeypatch):
    from src.services.user_library import list_saved_jobs, save_job

    save_job(OWNER, "AcmeCo", "Data Analyst")
    monkeypatch.setattr(pv, "run_job_analysis", lambda **kwargs: _fake_result())
    monkeypatch.setattr(pv, "llm_config_problem", lambda: None)
    app = _run_finder()
    app.checkbox(key="jf_mock_llm").set_value(True).run()
    _button(app, "Analyze Job").click().run()

    _button(app, jf.SAVE_JOB_LABEL).click().run()

    assert len(list_saved_jobs(OWNER)) == 1
    assert any("different opportunity" in warning.value for warning in app.warning)

    app.button(key="job_finder_confirm_different").click().run()

    assert len(list_saved_jobs(OWNER)) == 2


def test_saving_an_unnamed_job_is_refused(monkeypatch):
    from src.services.user_library import list_saved_jobs

    unnamed = _fake_result()
    unnamed["parsed_jd"].company = "not specified"
    monkeypatch.setattr(pv, "run_job_analysis", lambda **kwargs: unnamed)
    monkeypatch.setattr(pv, "llm_config_problem", lambda: None)
    app = _run_finder()
    app.checkbox(key="jf_mock_llm").set_value(True).run()
    _button(app, "Analyze Job").click().run()

    _button(app, jf.SAVE_JOB_LABEL).click().run()

    assert list_saved_jobs(OWNER) == []
    assert any(jf.SAVE_JOB_UNKNOWN_MESSAGE in error.value for error in app.error)
