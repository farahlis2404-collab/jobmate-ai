"""Numbers and activity for the Overview page, computed from saved records only."""

from src.tools.application_status import STATUS_INTERVIEWING
from src.tools.contact_details import contact_from_profile

STATUS_INTERVIEW = STATUS_INTERVIEWING
PERCENT = 100


def summary_stats(applications: list[dict]) -> dict:
    """Headline counts. `average_match` is a whole percent, or None when no record has a score."""
    scores = [
        float(app["match_score"])
        for app in applications
        if isinstance(app.get("match_score"), (int, float))
    ]
    average = round(sum(scores) / len(scores) * PERCENT) if scores else None
    return {
        "total": len(applications),
        "interviews": sum(1 for app in applications if app.get("status") == STATUS_INTERVIEW),
        "average_match": average,
    }


def profile_completeness(profile: dict | None) -> int:
    """Percent of the profile sections that are filled in: contact, education, skills, projects."""
    if not isinstance(profile, dict):
        return 0
    contact = contact_from_profile(profile)
    skills = profile.get("skills") if isinstance(profile.get("skills"), dict) else {}
    checks = [
        bool(contact["name"]),
        bool(contact["email"]),
        bool(contact["phone"]),
        bool(profile.get("education")),
        any(skills.get(category) for category in skills),
        bool(profile.get("projects")),
    ]
    return round(sum(checks) / len(checks) * PERCENT)


def welcome_name(profile: dict | None, email: str) -> str:
    """Display name for the greeting: contact name, else the part of the email before '@'."""
    name = contact_from_profile(profile or {})["name"]
    if name:
        return name.split()[0]
    return (email or "there").split("@")[0]
