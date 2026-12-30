"""Overview panel: the full 'Today's actions' list."""

from datetime import datetime

import streamlit as st

from src.tools.todays_actions import todays_actions

NO_ACTIONS_MESSAGE = "Nothing urgent today. Analyse a new job in Find Jobs to keep your pipeline moving."


def render_todays_actions(applications: list[dict], profile: dict | None) -> None:
    st.subheader("Today's actions")
    actions = todays_actions(applications, datetime.now(), profile)
    if not actions:
        st.info(NO_ACTIONS_MESSAGE)
        return
    for action in actions:
        st.markdown(f"- **{action['action']}**  \n  {action['reason']}")
