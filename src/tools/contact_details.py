"""Contact details (name, email, phone) kept on a candidate profile so generated letters are complete."""

import re
from typing import Any

CONTACT_KEY = "contact"
CONTACT_FIELDS = ("name", "email", "phone")
CONTACT_LABELS = {"name": "name", "email": "email", "phone": "phone number"}
DEFAULT_NAME = "Candidate"

EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE_CANDIDATE_PATTERN = re.compile(r"\+?\d[\d\s\-()]{7,}\d")
NAME_LINE_PATTERN = re.compile(r"^[A-Za-z][A-Za-z.'\-]*(?: [A-Za-z][A-Za-z.'\-]*){1,3}$")
NON_NAME_WORDS = ("resume", "curriculum", "cv")
MIN_PHONE_DIGITS = 9
MAX_PHONE_DIGITS = 15


def _looks_like_phone(candidate: str) -> bool:
    digits = re.sub(r"\D", "", candidate)
    if not MIN_PHONE_DIGITS <= len(digits) <= MAX_PHONE_DIGITS:
        return False
    # Malaysian and international numbers start with "+" or "0"; this skips year ranges like 2019-2023.
    return candidate.startswith(("+", "0"))


def _find_phone(text: str) -> str:
    for match in PHONE_CANDIDATE_PATTERN.finditer(text):
        candidate = match.group(0).strip()
        if _looks_like_phone(candidate):
            return candidate
    return ""


def _find_name(text: str) -> str:
    """Guess the name from the first line of the resume. The user confirms it in the form."""
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if any(word in line.lower() for word in NON_NAME_WORDS):
            return ""
        return line if NAME_LINE_PATTERN.match(line) else ""
    return ""


def extract_contact(resume_text: str) -> dict[str, str]:
    """Best-effort contact details from raw resume text. No LLM call."""
    email_match = EMAIL_PATTERN.search(resume_text)
    return {
        "name": _find_name(resume_text),
        "email": email_match.group(0) if email_match else "",
        "phone": _find_phone(resume_text),
    }


def contact_from_profile(profile: dict[str, Any]) -> dict[str, str]:
    raw = profile.get(CONTACT_KEY) if isinstance(profile, dict) else None
    if not isinstance(raw, dict):
        raw = {}
    return {field: str(raw.get(field) or "").strip() for field in CONTACT_FIELDS}


def missing_contact_fields(profile: dict[str, Any]) -> list[str]:
    contact = contact_from_profile(profile)
    return [CONTACT_LABELS[field] for field in CONTACT_FIELDS if not contact[field]]


def candidate_name(profile: dict[str, Any]) -> str:
    """Name for documents: the contact name, then a legacy top-level name, then a neutral default."""
    name = contact_from_profile(profile)["name"] or str((profile or {}).get("name") or "").strip()
    return name or DEFAULT_NAME
