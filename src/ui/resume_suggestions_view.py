"""Resume suggestions (F4) for one tracked application. A checklist from stored data: it changes nothing."""

import streamlit as st

from src.services.resume_tailoring import STATUS_NO_BREAKDOWN, STATUS_NO_RUN, STATUS_OK, suggestions_for_application


def render_resume_suggestions(owner_email: str, application_id: str) -> None:
    st.markdown("**Resume suggestions**")
    result = suggestions_for_application(owner_email, application_id)
    status = result["status"]
    if status == STATUS_NO_RUN:
        st.info("No analysis is linked to this application yet. Run an analysis for this job to see suggestions.")
        return
    if status == STATUS_NO_BREAKDOWN:
        st.info("Suggestions are not available: this analysis ran before F2b.")
        return
    assert status == STATUS_OK

    suggestions = result["suggestions"]
    st.caption("A checklist from your analysis. Nothing here changes your profile.")
    if suggestions["covered"]:
        st.markdown("**Already covered**")
        for item in suggestions["covered"]:
            st.markdown(f"- {item['skill']}")
            st.caption(f"From your profile: {item['profile_evidence']}")
    if suggestions["partial"]:
        st.markdown("**Described but not listed**")
        for item in suggestions["partial"]:
            st.markdown(f"- {item['suggestion']}")
            st.caption(f"From your profile: {item['profile_evidence']}")
    if suggestions["gaps"]:
        st.markdown("**No evidence in your profile**")
        for item in suggestions["gaps"]:
            st.markdown(f"- {item['suggestion']}")
