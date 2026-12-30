"""Overview page sections: next best action, headline numbers and recent activity."""

from datetime import datetime
from html import escape

import pandas as pd
import streamlit as st

from src.tools.activity_feed import activity_rows
from src.tools.overview_stats import profile_completeness, summary_stats
from src.tools.todays_actions import todays_actions

NEXT_ACTION_FALLBACK = "Analyse a job in Find Jobs to see how well it matches your profile."
NO_ACTIVITY_MESSAGE = "No activity yet. Save an application to see changes here."
OVERVIEW_ACTIVITY_LIMIT = 5


def render_next_action(applications: list[dict], profile: dict | None) -> None:
    actions = todays_actions(applications, datetime.now(), profile)
    if actions:
        headline = escape(actions[0]["action"])
        detail = escape(actions[0]["reason"])
    else:
        headline = escape(NEXT_ACTION_FALLBACK)
        detail = ""
    st.markdown(
        '<div class="jm-card jm-next-action">'
        '<div class="jm-card-title">Your next best action</div>'
        f'<div class="jm-next-text"><b>{headline}</b></div>'
        f'<div class="jm-stat">{detail}</div>'
        '</div>',
        unsafe_allow_html=True,
    )


def render_headline_numbers(applications: list[dict], profile: dict | None, saved_count: int) -> None:
    stats = summary_stats(applications)
    saved_col, interview_col, profile_col = st.columns(3)
    saved_col.metric("Saved jobs", saved_count)
    interview_col.metric("Interview invitations", stats["interviews"])
    profile_col.metric("Profile completeness", f"{profile_completeness(profile)}%")


def render_recent_activity(events: list[dict]) -> None:
    """Latest application events first. `events` come from application_events for this account."""
    st.subheader("Recent activity")
    if not events:
        st.info(NO_ACTIVITY_MESSAGE)
        return
    st.dataframe(pd.DataFrame(activity_rows(events)), width="stretch", hide_index=True)
