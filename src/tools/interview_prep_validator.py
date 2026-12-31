"""Checks a model answer before anything is stored. Rejects the whole answer on any problem.

Messages never echo the model's text, so a bad answer cannot leak into the page or the logs.
"""

import json

MIN_QUESTIONS = 5
MAX_QUESTIONS = 12
MIN_OUTLINE_POINTS = 2
MAX_OUTLINE_POINTS = 5
QUESTION_TYPES = ("technical", "behavioural")
EVIDENCE_STATUSES = ("profile", "gap")


class InvalidPrepOutput(ValueError):
    """The model's answer does not match the agreed shape or cites text that was not sent."""


def _text(value: object) -> str | None:
    return value.strip() if isinstance(value, str) and value.strip() else None


def _check_question(index: int, question: object, profile_text: str) -> dict:
    if not isinstance(question, dict):
        raise InvalidPrepOutput(f"Question {index + 1} is not an object.")
    kind = question.get("type")
    if kind not in QUESTION_TYPES:
        raise InvalidPrepOutput(f"Question {index + 1} has an unknown type.")
    prompt = _text(question.get("question"))
    why = _text(question.get("why_asked"))
    if prompt is None or why is None:
        raise InvalidPrepOutput(f"Question {index + 1} is missing its question or reason.")
    outline = question.get("answer_outline")
    if not isinstance(outline, list) or not MIN_OUTLINE_POINTS <= len(outline) <= MAX_OUTLINE_POINTS:
        raise InvalidPrepOutput(f"Question {index + 1} needs {MIN_OUTLINE_POINTS} to {MAX_OUTLINE_POINTS} outline points.")
    points = [_text(point) for point in outline]
    if any(point is None for point in points):
        raise InvalidPrepOutput(f"Question {index + 1} has an empty outline point.")
    status = question.get("evidence_status")
    evidence = question.get("profile_evidence")
    if status not in EVIDENCE_STATUSES:
        raise InvalidPrepOutput(f"Question {index + 1} has an unknown evidence status.")
    if status == "profile":
        cited = _text(evidence)
        if cited is None or cited not in profile_text:
            raise InvalidPrepOutput(f"Question {index + 1} cites profile text that was not provided.")
    elif evidence is not None:
        raise InvalidPrepOutput(f"Question {index + 1} is a gap question and must not cite evidence.")
    return {
        "type": kind,
        "question": prompt,
        "why_asked": why,
        "answer_outline": points,
        "evidence_status": status,
        "profile_evidence": _text(evidence) if status == "profile" else None,
    }


def validate_output(raw: str, profile_text: str) -> list[dict]:
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        raise InvalidPrepOutput("The model's answer was not valid JSON.") from None
    questions = data.get("questions") if isinstance(data, dict) else None
    if not isinstance(questions, list):
        raise InvalidPrepOutput("The model's answer has no question list.")
    if not MIN_QUESTIONS <= len(questions) <= MAX_QUESTIONS:
        raise InvalidPrepOutput(f"Expected {MIN_QUESTIONS} to {MAX_QUESTIONS} questions, got {len(questions)}.")
    return [_check_question(index, question, profile_text) for index, question in enumerate(questions)]
