from streamlit.testing.v1 import AppTest

from src.db.stores import DbApplicationStore
from src.tools.application_tracker import ApplicationTracker
from src.ui.application_tracker_view import NO_APPLICATIONS_MESSAGE, STATUS_KEY_PREFIX

OWNER = "tracker-owner@example.com"


def _record(app_id, status, company):
    return {
        "id": app_id,
        "company": company,
        "role": "Analyst",
        "status": status,
        "match_score": 0.5,
        "notes": [],
        "created_at": "2026-12-01 10:00:00",
        "updated_at": "2026-12-01 10:00:00",
    }


def _render(email: str) -> AppTest:
    source = (
        "import streamlit as st\n"
        "import src.ui.application_tracker_view as view\n"
        f"st.session_state['signed_in_email'] = {email!r}\n"
        "view.render_application_tracker()\n"
    )
    app = AppTest.from_string(source, default_timeout=60)
    app.run()
    return app


def _store() -> ApplicationTracker:
    return ApplicationTracker(DbApplicationStore(OWNER))


def test_account_without_applications_sees_the_empty_state():
    app = _render(OWNER)

    assert not app.exception
    assert any(info.value == NO_APPLICATIONS_MESSAGE for info in app.info)


def test_changing_a_status_in_the_dropdown_is_saved_to_the_database():
    _store().add_application(_record("app-1", "applied", "AcmeCo"))

    app = _render(OWNER)
    app.selectbox(key=f"{STATUS_KEY_PREFIX}app-1").set_value("interviewing").run()

    assert not app.exception
    assert _store().find_application("app-1")["status"] == "interviewing"
    assert any("interviewing" in success.value for success in app.success)


def test_status_filter_shows_only_matching_applications():
    _store().add_application(_record("app-1", "applied", "AppliedCo"))
    _store().add_application(_record("app-2", "offer", "OfferCo"))

    app = _render(OWNER)
    app.selectbox(key="tracker_filter").set_value("offer").run()

    assert not app.exception
    assert app.selectbox(key=f"{STATUS_KEY_PREFIX}app-2") is not None
    keys = [widget.key for widget in app.selectbox if widget.key and widget.key.startswith(STATUS_KEY_PREFIX)]
    assert keys == [f"{STATUS_KEY_PREFIX}app-2"]
