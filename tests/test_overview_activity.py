"""Overview's Recent activity comes from application_events, newest first, for the signed-in account only."""

from streamlit.testing.v1 import AppTest

from src.db.stores import DbApplicationStore
from src.tools.application_tracker import ApplicationTracker

OWNER = "overview-owner@example.com"
OTHER = "overview-other@example.com"


def _record(app_id: str, company: str) -> dict:
    return {
        "id": app_id,
        "company": company,
        "role": "Data Intern",
        "status": "applied",
        "match_score": 0.5,
        "notes": [],
        "created_at": "2026-12-03 09:00:00",
        "updated_at": "2026-12-04 09:00:00",
    }


def _render_overview(email: str) -> AppTest:
    source = (
        "import streamlit as st\n"
        "import src.ui.overview_view as ov\n"
        "from src.ui.owner_context import owner_tracker_store\n"
        f"st.session_state['signed_in_email'] = {email!r}\n"
        "ov.render_recent_activity(owner_tracker_store().recent_events(limit=ov.OVERVIEW_ACTIVITY_LIMIT))\n"
    )
    app = AppTest.from_string(source, default_timeout=60)
    app.run()
    return app


def test_overview_activity_lists_latest_events_first_from_application_events():
    tracker = ApplicationTracker(DbApplicationStore(OWNER))
    tracker.add_application(_record("ov-1", "OverviewCo"))
    tracker.update_status("ov-1", "interviewing")

    app = _render_overview(OWNER)

    assert not app.exception
    table = app.dataframe[0].value
    assert list(table["Event"])[:2] == ["Status changed", "Application created"]
    assert table["Detail"].tolist()[0] == "applied -> interviewing"


def test_overview_activity_keeps_the_five_most_recent_events():
    tracker = ApplicationTracker(DbApplicationStore(OWNER))
    for number in range(4):
        tracker.add_application(_record(f"many-{number}", f"ManyCo{number}"))
    tracker.update_status("many-0", "applied")
    tracker.update_status("many-0", "interviewing")

    app = _render_overview(OWNER)

    table = app.dataframe[0].value
    assert len(table) == 5
    assert table["Event"].tolist()[0] == "Status changed"


def test_overview_activity_never_shows_another_accounts_events():
    ApplicationTracker(DbApplicationStore(OTHER)).add_application(_record("theirs-ov", "OtherOverviewCo"))

    app = _render_overview(OWNER)

    assert not app.dataframe
    assert app.info
