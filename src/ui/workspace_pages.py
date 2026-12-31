"""Workspace and account pages added in Phase 1: Saved Jobs, Activity, planned tools, My Profile and Settings."""

import pandas as pd
import streamlit as st

from src.services.profiles import load_latest_profile
from src.services.user_library import list_saved_jobs
from src.tools.activity_feed import activity_rows
from src.tools.contact_details import contact_from_profile
from src.tools.overview_stats import profile_completeness
from src.ui.owner_context import current_owner, owner_tracker_store
from src.ui.auth_page import sign_out, signed_in_email
from src.ui.components import render_coming_soon, render_section_header
from src.ui.profile_form import profile_summary_markdown
from src.ui.saved_job_actions import attempt_save, remove_saved, render_save_feedback
from src.ui.interview_prep_view import render_interview_prep
from src.ui.job_skills_view import render_job_breakdown
from src.ui.skills_gap_view import render_skills_gap
from src.utils.demo_mode import is_demo_mode

PERCENT = 100
NO_SAVED_JOBS_MESSAGE = "No saved jobs yet. Save a job with the form above, or from the results in Find Jobs."
NO_ACTIVITY_MESSAGE = "No activity yet. Changes to your applications will appear here."
ACTIVITY_LIMIT = 100
SAVE_SOURCE = "saved_jobs"


def _owner() -> str:
    return current_owner()


def _render_save_form() -> None:
    with st.form("save_job_form", clear_on_submit=True):
        st.subheader("Save a job")
        company = st.text_input("Company", key="save_job_company")
        role = st.text_input("Role", key="save_job_role")
        link = st.text_input("Link to the posting (optional)", key="save_job_link")
        description = st.text_area("Job description (optional)", key="save_job_description", height=120)
        submitted = st.form_submit_button("Save job", key="save_job_submit")

    if submitted:
        attempt_save(
            {"company": company, "role": role, "source_url": link, "jd_text": description},
            SAVE_SOURCE,
        )


def _render_saved_row(job: dict) -> None:
    info_col, action_col = st.columns([4, 1], vertical_alignment="center")
    with info_col:
        st.markdown(f"**{job['role']}** · {job['company']}")
        saved_on = (job.get("saved_at") or "")[:10]
        st.caption(f"Saved {saved_on}" + (f" · [Posting]({job['source_url']})" if job.get("source_url") else ""))
    with action_col:
        st.button(
            "Remove",
            key=f"remove_saved_{job['id']}",
            on_click=remove_saved,
            args=(job["id"], SAVE_SOURCE),
        )


def page_saved_jobs() -> None:
    render_section_header("Saved Jobs", "Jobs you saved to look at later. Applying is tracked in Applications.")
    _render_save_form()
    render_save_feedback(SAVE_SOURCE)

    st.subheader("Your saved jobs")
    saved = list_saved_jobs(_owner())
    if not saved:
        st.info(NO_SAVED_JOBS_MESSAGE)
        return
    for job in saved:
        with st.container(border=True):
            _render_saved_row(job)


def page_activity() -> None:
    render_section_header("Activity", "Changes to your applications, newest first.")
    events = owner_tracker_store().recent_events(limit=ACTIVITY_LIMIT)
    if not events:
        st.info(NO_ACTIVITY_MESSAGE)
        return
    st.dataframe(pd.DataFrame(activity_rows(events)), width="stretch", hide_index=True)
    st.caption("Recorded when an application is created, its status changes, or its details are edited.")


def page_interview_prep() -> None:
    render_section_header("Interview Preparation", "Practice questions based on the jobs you are applying to.")
    render_interview_prep(current_owner())
    render_coming_soon(
        (
            "Write your answers and get feedback on them",
            "STAR method guidance for behavioural questions",
            "Progress tracked across practice sessions",
        ),
        phase="Phase 5",
    )


def page_skills_gap() -> None:
    render_section_header("Skills Gap Analysis", "How your skills compare with the roles you target.")
    st.caption("Missing skills for each job already appear in its match report on Find Jobs.")
    render_skills_gap(current_owner())
    render_job_breakdown(current_owner())
    render_coming_soon(
        (
            "Suggested certifications, linked to sources",
            "A personalised learning roadmap",
        ),
        phase="Phase 6",
    )


def page_my_profile() -> None:
    render_section_header("My Profile", "Your contact details and profile summary.")
    profile = load_latest_profile(_owner())
    if profile is None:
        st.info("No profile saved yet. Build one in Resume Studio from the sidebar.")
        return
    completeness = profile_completeness(profile)
    st.progress(completeness / PERCENT, text=f"Profile completeness: {completeness}%")
    contact = contact_from_profile(profile)
    st.write(f"**{contact['name'] or 'Name not set'}**")
    st.markdown(profile_summary_markdown(profile))
    st.caption("To change your profile, open Resume Studio from the sidebar.")


def page_settings() -> None:
    render_section_header("Settings", "Account, mode and where your data is stored.")
    st.subheader("Account")
    st.write(f"Signed in as {signed_in_email()}")
    st.button("Sign out", key="settings_sign_out", on_click=sign_out)

    st.subheader("Mode")
    if is_demo_mode():
        st.write("Demo mode is on: visitors see sample data and mock AI.")
    else:
        st.write("Demo mode is off.")
    st.caption("Use the sun and moon switch at the top right to change the theme.")

    st.subheader("Where your data is stored")
    st.write("Your applications, profiles and account are stored in the JobMate database.")
    st.caption("Other accounts cannot see your data.")
