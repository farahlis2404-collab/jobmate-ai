"""F3 model input: bounded, no contact details, and every profile line the model may cite is in the text sent."""

import json
from pathlib import Path

from src.tools.interview_prep_input import (
    PROFILE_CHAR_LIMIT,
    REQUIREMENTS_CHAR_LIMIT,
    build_prep_input,
)
from src.tools.job_skill_breakdown import classify_job_skills

PROFILE = json.loads(Path("data/candidate_profile.example.json").read_text(encoding="utf-8"))
REQUIRED = ["Experience with Python and PyTorch.", "Strong communication and documentation skills."]
PREFERRED = ["Experience with OCR, document AI, or multimodal AI systems."]


def _input(profile=PROFILE, required=REQUIRED, preferred=PREFERRED):
    breakdown = classify_job_skills(required, preferred, profile)
    return build_prep_input({"required_skills": required, "preferred_skills": preferred}, breakdown, profile)


def test_requirements_and_profile_text_are_present_and_sized():
    prep = _input()

    assert "Python" in prep["requirements_text"]
    assert len(prep["requirements_text"]) <= REQUIREMENTS_CHAR_LIMIT
    assert len(prep["profile_text"]) <= PROFILE_CHAR_LIMIT
    assert prep["truncated"] is False


def test_contact_details_never_reach_the_model_input():
    profile = {**PROFILE, "contact": {"name": "Ada Lovelace", "email": "ada@example.com", "phone": "+60 12-345 6789"}}

    prep = _input(profile=profile)
    sent = prep["requirements_text"] + prep["profile_text"]

    assert "ada@example.com" not in sent
    assert "+60 12-345 6789" not in sent
    assert "Ada Lovelace" not in sent


def test_every_profile_evidence_from_the_breakdown_is_in_the_profile_text():
    breakdown = classify_job_skills(REQUIRED, PREFERRED, PROFILE)
    prep = _input()

    cited = [item["profile_evidence"] for key in ("matched", "partial") for item in breakdown[key]]
    assert cited, "the sample profile should give at least one matched or partial skill"
    for evidence in cited:
        assert evidence in prep["profile_text"]


def test_oversized_requirements_are_cut_at_a_line_and_flagged():
    long_sentence = "Experience with Python. " * 400
    prep = _input(required=[long_sentence])

    assert len(prep["requirements_text"]) <= REQUIREMENTS_CHAR_LIMIT
    assert prep["truncated"] is True


def test_oversized_profile_is_cut_and_flagged():
    big = {**PROFILE, "projects": [{"name": "Huge", "description": "Built a model. " * 600}]}

    prep = _input(profile=big)

    assert len(prep["profile_text"]) <= PROFILE_CHAR_LIMIT
    assert prep["truncated"] is True


def test_sections_used_are_listed_for_the_page():
    prep = _input()

    assert prep["sections"] == ["job requirements", "skill fit from the analysis", "profile experience and projects"]
