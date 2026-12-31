"""F4 rules: suggestions come only from the stored breakdown; missing skills never become an unconditional "add"."""

import json
from pathlib import Path

from src.tools.interview_prep_input import build_prep_input
from src.tools.job_skill_breakdown import classify_job_skills
from src.tools.resume_tailoring import GAP_CONDITION, suggestions_for

PROFILE = json.loads(Path("data/candidate_profile.example.json").read_text(encoding="utf-8"))
REQUIRED = ["Experience with Python and PyTorch.", "Strong communication and documentation skills."]
PREFERRED = ["Experience with OCR, document AI, or multimodal AI systems."]
PREPROCESSING_LINE = "projects[0] Paper Reproduction: provided a preprocessing workflow."


def _item(skill: str, evidence=None, jd="Experience with the skill.") -> dict:
    return {"skill": skill, "kind": "required", "jd_evidence": jd, "profile_evidence": evidence}


def _breakdown(matched=(), partial=(), missing=()) -> dict:
    return {"matched": list(matched), "partial": list(partial), "missing": list(missing), "unclassified": []}


def test_partial_skill_is_named_and_quotes_its_profile_line():
    result = suggestions_for(_breakdown(partial=[_item("Data Preprocessing", PREPROCESSING_LINE)]))

    [partial] = result["partial"]
    assert partial["skill"] == "Data Preprocessing"
    assert partial["profile_evidence"] == PREPROCESSING_LINE
    assert "Data Preprocessing" in partial["suggestion"]


def test_matched_skill_is_reported_as_covered_with_its_line():
    result = suggestions_for(_breakdown(matched=[_item("Python", "skills.programming: Python")]))

    assert result["covered"] == [{"skill": "Python", "profile_evidence": "skills.programming: Python"}]


def test_every_missing_skill_carries_the_only_if_true_condition():
    result = suggestions_for(_breakdown(missing=[_item("OCR"), _item("Document AI")]))

    assert len(result["gaps"]) == 2
    for gap in result["gaps"]:
        assert GAP_CONDITION in gap["suggestion"]
        assert not gap["suggestion"].lower().startswith("add")


def test_gap_suggestion_quotes_the_job_sentence():
    result = suggestions_for(_breakdown(missing=[_item("OCR", jd="Experience with OCR systems.")]))

    assert "Experience with OCR systems." in result["gaps"][0]["suggestion"]


def test_empty_breakdown_gives_empty_lists():
    assert suggestions_for(_breakdown()) == {"covered": [], "partial": [], "gaps": []}


def test_every_cited_profile_line_was_in_the_sample_input():
    breakdown = classify_job_skills(REQUIRED, PREFERRED, PROFILE)
    profile_text = build_prep_input(
        {"required_skills": REQUIRED, "preferred_skills": PREFERRED}, breakdown, PROFILE
    )["profile_text"]

    result = suggestions_for(breakdown)

    cited = [item["profile_evidence"] for item in result["covered"] + result["partial"]]
    assert cited, "the sample should cite at least one profile line"
    for line in cited:
        assert line in profile_text
