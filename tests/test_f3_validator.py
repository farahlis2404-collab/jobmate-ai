"""F3 output validation: nothing is accepted unless it has the agreed shape and cites only text that was sent."""

import json

import pytest

from src.tools.interview_prep_validator import InvalidPrepOutput, validate_output

PROFILE_TEXT = "skills.programming: Python\nprojects[0] Paper Reproduction: built a preprocessing workflow."


def _question(**overrides):
    question = {
        "type": "technical",
        "question": "How have you used Python?",
        "why_asked": "Experience with Python and PyTorch.",
        "answer_outline": ["Name the project", "Explain your role"],
        "evidence_status": "profile",
        "profile_evidence": "skills.programming: Python",
    }
    return {**question, **overrides}


def _raw(count: int, **overrides) -> str:
    return json.dumps({"questions": [_question(**overrides) for _ in range(count)]})


def test_five_to_twelve_valid_questions_are_accepted():
    for count in (5, 12):
        assert len(validate_output(_raw(count), PROFILE_TEXT)) == count


@pytest.mark.parametrize("count", [0, 4, 13])
def test_question_count_outside_five_to_twelve_is_rejected(count):
    with pytest.raises(InvalidPrepOutput):
        validate_output(_raw(count), PROFILE_TEXT)


def test_invalid_json_is_rejected():
    with pytest.raises(InvalidPrepOutput):
        validate_output("not json at all", PROFILE_TEXT)


def test_evidence_that_is_not_in_the_sent_profile_text_is_rejected():
    with pytest.raises(InvalidPrepOutput):
        validate_output(_raw(5, profile_evidence="skills.programming: Rust"), PROFILE_TEXT)


def test_profile_status_without_evidence_is_rejected():
    with pytest.raises(InvalidPrepOutput):
        validate_output(_raw(5, profile_evidence=None), PROFILE_TEXT)


def test_gap_question_has_no_evidence_and_is_accepted():
    gap = _question(evidence_status="gap", profile_evidence=None)
    raw = json.dumps({"questions": [_question()] * 4 + [gap]})

    accepted = validate_output(raw, PROFILE_TEXT)

    assert accepted[-1]["evidence_status"] == "gap"


def test_gap_question_that_cites_evidence_is_rejected():
    gap = _question(evidence_status="gap", profile_evidence="skills.programming: Python")
    raw = json.dumps({"questions": [_question()] * 4 + [gap]})

    with pytest.raises(InvalidPrepOutput):
        validate_output(raw, PROFILE_TEXT)


def test_unknown_question_type_is_rejected():
    with pytest.raises(InvalidPrepOutput):
        validate_output(_raw(5, type="trivia"), PROFILE_TEXT)


@pytest.mark.parametrize("outline", [[], ["only one"], ["a", "b", "c", "d", "e", "f"], ["", "ok"]])
def test_answer_outline_must_have_two_to_five_non_empty_points(outline):
    with pytest.raises(InvalidPrepOutput):
        validate_output(_raw(5, answer_outline=outline), PROFILE_TEXT)


def test_error_message_does_not_echo_model_output():
    with pytest.raises(InvalidPrepOutput) as info:
        validate_output("SECRET-TEXT-FROM-MODEL", PROFILE_TEXT)

    assert "SECRET-TEXT-FROM-MODEL" not in str(info.value)
