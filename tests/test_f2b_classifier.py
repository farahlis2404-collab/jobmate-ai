"""F2b classifier: matched, partially matched and missing skills per job. Deterministic; no AI call."""

import json
from pathlib import Path

from src.agents.jd_parser import JDParser
from src.tools.file_loader import load_text
from src.tools.job_skill_breakdown import classify_job_skills

SAMPLE_PROFILE = Path("data/candidate_profile.example.json")


def _sample():
    parsed = JDParser().parse(load_text("data/sample_jd.txt"), use_llm_parser=False)
    profile = json.loads(SAMPLE_PROFILE.read_text(encoding="utf-8"))
    return parsed, profile


def _classify(required: list[str], preferred: list[str], profile: dict | None = None) -> dict:
    return classify_job_skills(required, preferred, profile or {"skills": {}, "projects": []})


def test_sample_job_matches_the_expected_classification():
    parsed, profile = _sample()

    result = classify_job_skills(parsed.required_skills, parsed.preferred_skills, profile)

    assert sorted(item["skill"] for item in result["matched"]) == sorted([
        "Python", "Machine Learning", "Computer Vision", "Image Processing", "Deep Learning",
        "PyTorch", "OpenCV", "LLM", "AI Agents",
    ])
    assert [item["skill"] for item in result["partial"]] == ["Data Preprocessing"]
    assert sorted(item["skill"] for item in result["missing"]) == ["Document AI", "Multimodal AI", "OCR"]
    assert len(result["unclassified"]) == 3


def test_each_skill_is_in_exactly_one_category():
    parsed, profile = _sample()
    result = classify_job_skills(parsed.required_skills, parsed.preferred_skills, profile)

    names = [item["skill"] for key in ("matched", "partial", "missing") for item in result[key]]

    assert len(names) == len(set(names)) == 13


def test_every_item_has_jd_evidence_and_matched_or_partial_items_have_profile_evidence():
    parsed, profile = _sample()
    result = classify_job_skills(parsed.required_skills, parsed.preferred_skills, profile)

    for key in ("matched", "partial", "missing"):
        for item in result[key]:
            assert item["jd_evidence"] in (parsed.required_skills + parsed.preferred_skills)
    for item in result["matched"] + result["partial"]:
        assert item["profile_evidence"]


def test_exact_profile_evidence_for_the_sample_profile():
    parsed, profile = _sample()
    result = classify_job_skills(parsed.required_skills, parsed.preferred_skills, profile)
    matched = {item["skill"]: item for item in result["matched"]}
    partial = result["partial"][0]

    assert matched["Python"]["profile_evidence"] == "skills.programming: Python"
    assert matched["OpenCV"]["profile_evidence"] == "skills.tools: OpenCV"
    assert matched["LLM"]["profile_evidence"] == "skills.agent_ai: LLM Agents"
    assert partial["profile_evidence"].startswith("projects[0] Paper Reproduction: ")
    assert "provided a preprocessing workflow" in partial["profile_evidence"]


def test_missing_items_have_no_profile_evidence_and_point_to_the_preferred_sentence():
    parsed, profile = _sample()
    result = classify_job_skills(parsed.required_skills, parsed.preferred_skills, profile)

    for item in result["missing"]:
        assert item["kind"] == "preferred"
        assert item["jd_evidence"] == (
            "Experience with OCR, document AI, or multimodal AI systems."
        )


def test_word_boundaries_stop_substring_matches():
    result = _classify(["Experience with cpython internals."], [])

    assert [item["skill"] for item in result["matched"]] == []
    assert len(result["unclassified"]) == 1


def test_documentation_does_not_match_document_ai():
    result = _classify(["Strong documentation skills."], [])

    assert all(item["skill"] != "Document AI" for item in result["missing"] + result["matched"] + result["partial"])


def test_profile_without_projects_or_experience_still_classifies():
    result = _classify(["Experience with OCR."], [], {"skills": {"tools": ["Git"]}})

    assert [item["skill"] for item in result["missing"]] == ["OCR"]


def test_classification_makes_no_ai_call(monkeypatch):
    import src.utils.llm_client as llm_client

    def refuse(*args, **kwargs):
        raise AssertionError("AI client constructed during classification")
    monkeypatch.setattr(llm_client, "OpenAIClient", refuse)
    monkeypatch.setattr(llm_client, "MockLLMClient", refuse)
    parsed, profile = _sample()

    result = classify_job_skills(parsed.required_skills, parsed.preferred_skills, profile)

    assert result["matched"]
