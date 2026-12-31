"""Per-job skills breakdown (F2b): which required and preferred skills the profile matches, partly matches or lacks.

Deterministic, no AI call. Rules (decisions D3 and D4):
- matched: a vocabulary skill (or one of its aliases) appears in the profile's listed skills.
- partial: not listed, but an alias appears in a project or experience description.
- missing: neither.
Only requirement sentences are classified. A sentence with no vocabulary term is reported as unclassified.
"""

import re

from src.tools.job_skill_vocabulary import SKILL_VOCABULARY

PROFILE_TEXT_SECTIONS = ("projects", "experience")
TITLE_FIELDS = ("name", "title")


def _alias_pattern(alias: str) -> re.Pattern:
    """Whole-word, case-insensitive. A letter or digit next to the alias prevents a match."""
    return re.compile(r"(?<![A-Za-z0-9])" + re.escape(alias) + r"(?![A-Za-z0-9])", re.IGNORECASE)


_PATTERNS = {
    skill: [_alias_pattern(alias) for alias in aliases] for skill, aliases in SKILL_VOCABULARY.items()
}


def _mentions(text: str, skill: str) -> bool:
    return any(pattern.search(text) for pattern in _PATTERNS[skill])


def _listed_skills(profile: dict) -> list[tuple[str, str]]:
    groups = profile.get("skills") or {}
    return [(f"skills.{group}", skill) for group, skills in groups.items() for skill in skills or []]


def _first_listed_match(profile: dict, skill: str) -> str | None:
    for group, listed in _listed_skills(profile):
        if _mentions(listed, skill):
            return f"{group}: {listed}"
    return None


def _first_text_match(profile: dict, skill: str) -> str | None:
    for section in PROFILE_TEXT_SECTIONS:
        for index, entry in enumerate(profile.get(section) or []):
            description = entry.get("description") or ""
            if _mentions(description, skill):
                title = next((entry[field] for field in TITLE_FIELDS if entry.get(field)), "")
                return f"{section}[{index}] {title}: {description}"
    return None


def _first_jd_mentions(requirements: list[tuple[str, str]]) -> dict[str, tuple[str, str]]:
    """Skill -> (kind, sentence) for the first requirement sentence that mentions it."""
    found: dict[str, tuple[str, str]] = {}
    for kind, sentence in requirements:
        for skill in SKILL_VOCABULARY:
            if skill not in found and _mentions(sentence, skill):
                found[skill] = (kind, sentence)
    return found


def classify_job_skills(required: list[str], preferred: list[str], profile: dict) -> dict:
    """Matched, partial and missing skills for one job, each with evidence, plus unclassified sentences."""
    requirements = [("required", s) for s in required] + [("preferred", s) for s in preferred]
    mentions = _first_jd_mentions(requirements)
    result: dict[str, list[dict]] = {"matched": [], "partial": [], "missing": []}

    for skill in SKILL_VOCABULARY:
        if skill not in mentions:
            continue
        kind, sentence = mentions[skill]
        listed = _first_listed_match(profile, skill)
        if listed:
            result["matched"].append(_item(skill, kind, sentence, listed))
            continue
        described = _first_text_match(profile, skill)
        bucket = "partial" if described else "missing"
        result[bucket].append(_item(skill, kind, sentence, described))

    result["unclassified"] = [
        {"kind": kind, "sentence": sentence}
        for kind, sentence in requirements
        if not any(_mentions(sentence, skill) for skill in SKILL_VOCABULARY)
    ]
    return result


def _item(skill: str, kind: str, jd_sentence: str, profile_evidence: str | None) -> dict:
    return {"skill": skill, "kind": kind, "jd_evidence": jd_sentence, "profile_evidence": profile_evidence}
