"""Map a parsed resume profile onto the manual 'Build Profile from Input' form."""

from collections.abc import MutableMapping
from typing import Any

from src.tools.contact_details import CONTACT_FIELDS, contact_from_profile

# Form skill field -> parsed skill categories it is filled from.
SKILL_FIELD_SOURCES = {
    "programming": ("programming",),
    "ml_skills": ("machine_learning",),
    "tools": ("tools",),
    "domains": ("domains",),
    "others": ("other",),
}

# Form skill field -> session_state key of its text input.
SKILL_WIDGET_KEYS = {
    "programming": "skill_programming",
    "ml_skills": "skill_ml",
    "tools": "skill_tools",
    "domains": "skill_domains",
    "others": "skill_others",
}

CONTACT_WIDGET_KEYS = {
    "name": "contact_name",
    "email": "contact_email",
    "phone": "contact_phone",
}

PROFILE_FORM_FLAG_KEY = "profile_form_from_resume"


def _as_list(value: Any) -> list[str]:
    if isinstance(value, list):
        items = [str(item).strip() for item in value]
    elif value is None:
        items = []
    else:
        items = [str(value).strip()]
    return [item for item in items if item]


def _as_text(value: Any) -> str:
    return ", ".join(_as_list(value))


def _skill_text(skills: dict, categories: tuple[str, ...]) -> str:
    combined: list[str] = []
    for category in categories:
        combined.extend(_as_list(skills.get(category)))
    return ", ".join(combined)


def _education_entries(profile: dict) -> list[dict[str, str]]:
    entries = []
    for item in profile.get("education") or []:
        if not isinstance(item, dict):
            continue
        degree = _as_text(item.get("degree"))
        school = _as_text(item.get("school"))
        if degree or school:
            entries.append({
                "degree": degree,
                "school": school,
                # The parser stores a free-text 'details' line; the form's
                # focus field is the closest place for it.
                "focus": _as_text(item.get("focus") or item.get("details")),
            })
    return entries


def _project_entries(profile: dict) -> list[dict[str, str]]:
    entries = []
    for item in profile.get("projects") or []:
        if not isinstance(item, dict):
            continue
        name = _as_text(item.get("name"))
        if name:
            entries.append({
                "name": name,
                "description": _as_text(item.get("description")),
                "keywords": _as_text(item.get("keywords")),
            })
    return entries


def form_values_from_profile(profile: dict) -> dict[str, Any]:
    """Return the form values (education, projects, skill text) for a parsed profile."""
    if not isinstance(profile, dict):
        profile = {}
    skills = profile.get("skills")
    if not isinstance(skills, dict):
        skills = {}

    return {
        "education": _education_entries(profile),
        "projects": _project_entries(profile),
        "skills": {
            field: _skill_text(skills, categories)
            for field, categories in SKILL_FIELD_SOURCES.items()
        },
    }


SKILL_SECTIONS = (
    ("programming", "Programming"),
    ("machine_learning", "Machine learning & AI"),
    ("tools", "Tools"),
    ("domains", "Domains"),
    ("other", "Other"),
)


def profile_summary_markdown(profile: dict) -> str:
    """Render a profile as readable markdown instead of raw JSON."""
    if not isinstance(profile, dict):
        profile = {}
    skills = profile.get("skills")
    if not isinstance(skills, dict):
        skills = {}

    contact = contact_from_profile(profile)
    lines = ["**Contact**"]
    for field, label in (("name", "Name"), ("email", "Email"), ("phone", "Phone")):
        lines.append(f"- **{label}:** {contact[field] or 'not provided'}")

    lines += ["", "**Education**"]
    education = _education_entries(profile)
    if not education:
        lines.append("- None found")
    for entry in education:
        title = " · ".join(part for part in (entry["degree"], entry["school"]) if part)
        lines.append(f"- {title}")
        if entry["focus"]:
            lines.append(f"  - {entry['focus']}")

    lines += ["", "**Skills**"]
    for category, label in SKILL_SECTIONS:
        text = _skill_text(skills, (category,))
        if text:
            lines.append(f"- **{label}:** {text}")

    lines += ["", "**Projects**"]
    projects = _project_entries(profile)
    if not projects:
        lines.append("- None found")
    for entry in projects:
        lines.append(f"- **{entry['name']}**")
        if entry["description"]:
            lines.append(f"  - {entry['description']}")
        if entry["keywords"]:
            lines.append(f"  - Keywords: {entry['keywords']}")

    return "\n".join(lines)


def apply_profile_to_form(state: MutableMapping, profile: dict) -> None:
    """Write a parsed profile into session_state so the form widgets show it.

    Must run before the form widgets are created in the same script run.
    """
    values = form_values_from_profile(profile)

    state["profile_education"] = [
        {"degree": entry["degree"], "school": entry["school"], "focus": entry["focus"]}
        for entry in values["education"]
    ]
    state["profile_projects"] = [
        {"name": entry["name"], "description": entry["description"], "keywords": entry["keywords"]}
        for entry in values["projects"]
    ]

    for index, entry in enumerate(values["education"]):
        state[f"edu_degree_{index}"] = entry["degree"]
        state[f"edu_school_{index}"] = entry["school"]
        state[f"edu_focus_{index}"] = entry["focus"]

    for index, entry in enumerate(values["projects"]):
        state[f"project_name_{index}"] = entry["name"]
        state[f"project_description_{index}"] = entry["description"]
        state[f"project_keywords_{index}"] = entry["keywords"]

    for field, key in SKILL_WIDGET_KEYS.items():
        state[key] = values["skills"][field]

    contact = contact_from_profile(profile)
    for field in CONTACT_FIELDS:
        state[CONTACT_WIDGET_KEYS[field]] = contact[field]

    state[PROFILE_FORM_FLAG_KEY] = True
