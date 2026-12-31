"""Input for interview preparation (F3): bounded text from one analysis and the profile. No contact details.

Profile lines use the same wording as the skill breakdown's evidence (F2b), so a question can cite a line
and the validator can check that the line was really sent.
"""

REQUIREMENTS_CHAR_LIMIT = 3000
PROFILE_CHAR_LIMIT = 4000
MIN_PARTIAL_LINE = 40
TITLE_FIELDS = ("name", "title")
PROFILE_TEXT_SECTIONS = ("projects", "experience")
SECTIONS_USED = ("job requirements", "skill fit from the analysis", "profile experience and projects")


def _fit(lines: list[str], limit: int) -> tuple[str, bool]:
    """Join lines without going over the limit. A line that does not fit is cut at a word boundary."""
    kept: list[str] = []
    size = 0
    for line in lines:
        separator = 1 if kept else 0
        if size + separator + len(line) <= limit:
            kept.append(line)
            size += separator + len(line)
            continue
        room = limit - size - separator
        cut = line[:room].rsplit(" ", 1)[0] if room > 0 else ""
        if len(cut) >= MIN_PARTIAL_LINE:
            kept.append(cut)
        return "\n".join(kept), True
    return "\n".join(kept), False


def _requirement_lines(parsed_jd: dict) -> list[str]:
    lines = ["Required:"]
    lines += [f"- {sentence}" for sentence in parsed_jd.get("required_skills") or []]
    lines.append("Preferred:")
    lines += [f"- {sentence}" for sentence in parsed_jd.get("preferred_skills") or []]
    return lines


def _fit_lines(breakdown: dict) -> list[str]:
    lines = ["Skill fit from the analysis:"]
    for key, label in (("matched", "matched in listed skills"), ("partial", "described, not listed"), ("missing", "no evidence")):
        names = ", ".join(item["skill"] for item in breakdown.get(key) or [])
        lines.append(f"- {label}: {names or 'none'}")
    return lines


def _title(entry: dict) -> str:
    return next((entry[field] for field in TITLE_FIELDS if entry.get(field)), "")


def _profile_lines(profile: dict) -> list[str]:
    lines = [f"skills.{group}: {skill}" for group, skills in (profile.get("skills") or {}).items() for skill in skills or []]
    for section in PROFILE_TEXT_SECTIONS:
        for index, entry in enumerate(profile.get(section) or []):
            description = entry.get("description")
            if description:
                lines.append(f"{section}[{index}] {_title(entry)}: {description}")
    return lines


def build_prep_input(parsed_jd: dict, breakdown: dict, profile: dict) -> dict:
    requirement_lines, requirements_cut = _fit(
        _requirement_lines(parsed_jd) + _fit_lines(breakdown), REQUIREMENTS_CHAR_LIMIT
    )
    profile_text, profile_cut = _fit(_profile_lines(profile), PROFILE_CHAR_LIMIT)
    return {
        "requirements_text": requirement_lines,
        "profile_text": profile_text,
        "breakdown": breakdown,
        "sections": list(SECTIONS_USED),
        "truncated": requirements_cut or profile_cut,
    }
