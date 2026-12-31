"""Resume suggestions for one tracked application (F4): the latest completed analysis linked to it."""

import json

from src.auth.users import normalise_email
from src.db.database import session_scope
from src.db.repositories import AnalysisRunRepository, ApplicationRepository, UserRepository
from src.tools.resume_tailoring import suggestions_for

STATUS_OK = "ok"
STATUS_NO_RUN = "no_run"
STATUS_NO_BREAKDOWN = "no_breakdown"


def suggestions_for_application(owner_email: str, application_id: str, database_url: str | None = None) -> dict:
    """Return {"status", "suggestions"}. Another account's application gives the same answer as a missing one."""
    with session_scope(database_url) as session:
        owner = UserRepository(session).get_by_email(normalise_email(owner_email))
        if owner is None:
            return {"status": STATUS_NO_RUN, "suggestions": None}
        row_id = ApplicationRepository(session).application_row_id(owner.id, application_id)
        if row_id is None:
            return {"status": STATUS_NO_RUN, "suggestions": None}
        run = AnalysisRunRepository(session).latest_completed_for_application(owner.id, row_id)
    if run is None:
        return {"status": STATUS_NO_RUN, "suggestions": None}
    if run["skill_breakdown_json"] is None:
        return {"status": STATUS_NO_BREAKDOWN, "suggestions": None}
    return {"status": STATUS_OK, "suggestions": suggestions_for(json.loads(run["skill_breakdown_json"]))}
