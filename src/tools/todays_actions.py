"""Rule-based 'today's actions' list for the Overview page. No LLM call."""

from datetime import datetime

from src.tools.application_insights import FOLLOW_UP_DAYS, waiting_too_long
from src.tools.application_status import STATUS_INTERESTED, STATUS_INTERVIEWING
from src.tools.contact_details import missing_contact_fields

MAX_ACTIONS = 6
NOT_SPECIFIED = "not specified"

PRIORITY_OFFER = 0
PRIORITY_INTERVIEW = 1
PRIORITY_FOLLOW_UP = 2
PRIORITY_DECIDE = 3
PRIORITY_PROFILE = 4

STATUS_OFFER = "offer"
STATUS_INTERVIEW = STATUS_INTERVIEWING


def _job_label(app: dict) -> tuple[str, str]:
    return (app.get("company") or NOT_SPECIFIED, app.get("role") or NOT_SPECIFIED)


def _status_actions(applications: list[dict]) -> list[tuple[int, dict]]:
    actions = []
    for app in applications:
        company, role = _job_label(app)
        status = app.get("status")
        if status == STATUS_OFFER:
            actions.append((PRIORITY_OFFER, {
                "action": f"Respond to the offer from {company}",
                "reason": "Offers can have a deadline.",
            }))
        elif status == STATUS_INTERVIEW:
            actions.append((PRIORITY_INTERVIEW, {
                "action": f"Prepare for the {role} interview at {company}",
                "reason": "You are at the interview stage.",
            }))
        elif status == STATUS_INTERESTED:
            actions.append((PRIORITY_DECIDE, {
                "action": f"Decide whether to apply: {role} at {company}",
                "reason": "Saved but not applied yet.",
            }))
    return actions


def _follow_up_actions(applications: list[dict], today: datetime) -> list[tuple[int, dict]]:
    actions = []
    for app in waiting_too_long(applications, today):
        company, _role = _job_label(app)
        applied_on = (app.get("created_at") or NOT_SPECIFIED)[:10]
        actions.append((PRIORITY_FOLLOW_UP, {
            "action": f"Follow up with {company}",
            "reason": f"Applied on {applied_on} and no reply for more than {FOLLOW_UP_DAYS} days.",
        }))
    return actions


def _profile_actions(profile: dict | None) -> list[tuple[int, dict]]:
    if profile is None:
        return [(PRIORITY_PROFILE, {
            "action": "Build your profile on the Resume page",
            "reason": "Match reports and cover letters need your profile.",
        })]
    missing = missing_contact_fields(profile)
    if not missing:
        return []
    return [(PRIORITY_PROFILE, {
        "action": f"Add your {' and '.join(missing)} on the Resume page",
        "reason": "Cover letters need your contact details to be complete.",
    })]


def todays_actions(applications: list[dict], today: datetime, profile: dict | None) -> list[dict]:
    """Most urgent first, at most MAX_ACTIONS. `profile` is None when no profile is saved."""
    ranked = (
        _status_actions(applications)
        + _follow_up_actions(applications, today)
        + _profile_actions(profile)
    )
    ranked.sort(key=lambda item: item[0])
    return [action for _priority, action in ranked[:MAX_ACTIONS]]
