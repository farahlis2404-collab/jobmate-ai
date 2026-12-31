"""Application Tracker tab: summary, status filter, and per-application status dropdowns."""

from html import escape
from pathlib import Path

import streamlit as st

from src.tools.application_status import CANONICAL_STATUSES
from src.tools.application_tracker import ApplicationTracker
from src.ui.components import render_section_header
from src.ui.owner_context import current_owner, owner_tracker_store
from src.ui.resume_suggestions_view import render_resume_suggestions

STATUS_OPTIONS = CANONICAL_STATUSES
ALL_STATUSES = "All statuses"
UNKNOWN_VALUE = "not specified"
STATUS_KEY_PREFIX = "tracker_status_"
NO_APPLICATIONS_MESSAGE = "No applications yet. Save one from the Job Finder tab with \"Save application\" turned on."


def _status_choices(applications: list[dict]) -> list[str]:
    """Known statuses first, then any custom status already stored in the tracker."""
    custom = {
        app.get("status")
        for app in applications
        if app.get("status") and app.get("status") not in STATUS_OPTIONS
    }
    return [*STATUS_OPTIONS, *sorted(custom)]


def _change_status(tracker_path: str, app_id: str, select_key: str) -> None:
    """Callback: persist the newly selected status for one application."""
    new_status = st.session_state[select_key]
    try:
        ApplicationTracker(tracker_path).update_status(app_id, new_status)
    except ValueError:
        st.session_state["tracker_flash"] = ("error", f"Application {app_id} was not found.")
        return
    st.session_state["tracker_flash"] = ("success", f"Updated {app_id} to {new_status}.")


def _plural(word: str, count: int) -> str:
    return word if count == 1 else f"{word}s"


def _render_summary(applications: list[dict]) -> None:
    counts: dict[str, int] = {}
    for app in applications:
        status = app.get("status", UNKNOWN_VALUE)
        counts[status] = counts.get(status, 0) + 1

    chips = "".join(
        f'<span class="jm-chip"><b>{escape(status)}</b> {count}</span>'
        for status, count in counts.items()
    )
    st.markdown(
        '<div class="jm-card jm-summary">'
        f'<span class="jm-stat"><b>{len(applications)}</b> {_plural("application", len(applications))}</span>'
        f'<div class="jm-chips jm-summary-chips">{chips}</div>'
        '</div>',
        unsafe_allow_html=True,
    )


def _render_flash() -> None:
    flash = st.session_state.pop("tracker_flash", None)
    if flash is None:
        return
    kind, message = flash
    if kind == "error":
        st.error(message)
    else:
        st.success(message)


def _notes_text(app: dict) -> str:
    notes = app.get("notes") or []
    if isinstance(notes, str):
        return notes
    return "\n".join(str(note) for note in notes)


def _save_details(tracker_path: str, app_id: str, company: str, role: str, notes: str) -> None:
    """Persist edited company, role and notes, then show a confirmation after the rerun."""
    changes = {
        "company": company.strip() or UNKNOWN_VALUE,
        "role": role.strip() or UNKNOWN_VALUE,
        "notes": [notes.strip()] if notes.strip() else [],
    }
    try:
        ApplicationTracker(tracker_path).update_details(app_id, **changes)
    except ValueError as error:
        st.session_state["tracker_flash"] = ("error", str(error))
    else:
        st.session_state["tracker_flash"] = ("success", f"Saved details for {app_id}.")
    st.rerun()


def _match_report_bytes(app: dict) -> bytes | None:
    report_path = app.get("match_report_path")
    if not report_path or not Path(report_path).is_file():
        return None
    return Path(report_path).read_bytes()


def _render_details(app: dict, tracker_path: str) -> None:
    app_id = str(app.get("id", ""))
    with st.expander("Details and notes"):
        company = st.text_input("Company", value=str(app.get("company", "")), key=f"tracker_company_{app_id}")
        role = st.text_input("Role", value=str(app.get("role", "")), key=f"tracker_role_{app_id}")
        notes = st.text_area("Notes", value=_notes_text(app), key=f"tracker_notes_{app_id}")
        if st.button("Save details", key=f"tracker_save_{app_id}"):
            _save_details(tracker_path, app_id, company, role, notes)

        report_bytes = _match_report_bytes(app)
        if report_bytes is not None:
            st.download_button(
                "Download match report",
                data=report_bytes,
                file_name=f"{app_id}-match-report.md",
                mime="text/markdown",
                key=f"tracker_report_{app_id}",
            )
        else:
            st.caption("No match report saved for this application.")
        render_resume_suggestions(current_owner(), app_id)


def _render_application_row(app: dict, tracker_path: str, choices: list[str]) -> None:
    app_id = str(app.get("id", ""))
    select_key = f"{STATUS_KEY_PREFIX}{app_id}"
    current_status = app.get("status", choices[0])
    if select_key not in st.session_state:
        st.session_state[select_key] = current_status

    info_col, score_col, status_col = st.columns([3, 1, 2], vertical_alignment="center")
    with info_col:
        st.markdown(
            f'<div class="jm-app-title">{escape(str(app.get("company", UNKNOWN_VALUE)))}</div>'
            f'<div class="jm-app-sub">{escape(str(app.get("role", UNKNOWN_VALUE)))}</div>'
            f'<div class="jm-app-sub">Updated {escape(str(app.get("updated_at", UNKNOWN_VALUE)))}</div>',
            unsafe_allow_html=True,
        )
    with score_col:
        score = float(app.get("match_score") or 0)
        st.markdown(
            f'<div class="jm-score-pill">{round(score * 100)}%</div>',
            unsafe_allow_html=True,
        )
    with status_col:
        st.selectbox(
            "Status",
            choices,
            key=select_key,
            label_visibility="collapsed",
            on_change=_change_status,
            args=(tracker_path, app_id, select_key),
        )


def render_application_tracker() -> None:
    """Draw the tracker tab: path input, summary, filter, and status dropdown rows."""
    render_section_header("Applications", "Track every application and update its status.")

    tracker_path = owner_tracker_store()
    _render_flash()

    applications = ApplicationTracker(tracker_path).list_applications()
    if not applications:
        st.info(NO_APPLICATIONS_MESSAGE)
        return

    _render_summary(applications)

    choices = _status_choices(applications)
    status_filter = st.selectbox(
        "Filter by status",
        [ALL_STATUSES, *choices],
        key="tracker_filter",
    )
    visible = [
        app for app in applications
        if status_filter == ALL_STATUSES or app.get("status") == status_filter
    ]
    if not visible:
        st.info(f"No applications with status \"{status_filter}\".")
        return

    for app in visible:
        with st.container(border=True):
            _render_application_row(app, tracker_path, choices)
            _render_details(app, tracker_path)
