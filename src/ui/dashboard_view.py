"""Dashboard page: headline numbers and charts built from the application tracker."""

from collections import Counter

import altair as alt
import pandas as pd
import streamlit as st

from src.tools.application_status import STATUS_INTERVIEWING, STATUS_OFFER, STATUS_REJECTED, STATUS_WITHDRAWN
from src.tools.application_tracker import ApplicationTracker
from src.ui.theme import is_light_mode

NOT_SPECIFIED = "not specified"
POSITIVE_STATUSES = (STATUS_INTERVIEWING, STATUS_OFFER)
CLOSED_STATUSES = (STATUS_REJECTED, STATUS_WITHDRAWN)
TOP_ROLES_LIMIT = 5
PERCENT_SCALE = 100
DATE_PREFIX_LENGTH = 10
CHART_HEIGHT = 260
ACCENT_COLOUR = "#F97316"
DARK_TEXT_COLOUR = "#F3E9E0"
LIGHT_TEXT_COLOUR = "#14110F"
EMPTY_MESSAGE = (
    "No applications yet. Analyse a job and tick 'Save this application' "
    "to see your dashboard fill up."
)


def summarise(applications: list[dict]) -> dict:
    total = len(applications)
    scores = [float(app.get("match_score") or 0.0) for app in applications]
    average = round(sum(scores) / total * PERCENT_SCALE) if total else 0
    return {
        "total": total,
        "average_percent": average,
        "positive": sum(1 for app in applications if app.get("status") in POSITIVE_STATUSES),
        "active": sum(1 for app in applications if app.get("status") not in CLOSED_STATUSES),
    }


def status_counts(applications: list[dict]) -> pd.DataFrame:
    counts = Counter(app.get("status") or NOT_SPECIFIED for app in applications)
    return pd.DataFrame(list(counts.items()), columns=["status", "count"])


def top_roles(applications: list[dict], limit: int = TOP_ROLES_LIMIT) -> pd.DataFrame:
    roles = Counter(
        app.get("role")
        for app in applications
        if app.get("role") and app.get("role") != NOT_SPECIFIED
    )
    return pd.DataFrame(roles.most_common(limit), columns=["role", "count"])


def daily_counts(applications: list[dict]) -> pd.DataFrame:
    days = Counter(
        str(app["created_at"])[:DATE_PREFIX_LENGTH]
        for app in applications
        if app.get("created_at") and app.get("created_at") != NOT_SPECIFIED
    )
    return pd.DataFrame(sorted(days.items()), columns=["date", "applications"])


def _styled(chart: alt.Chart, light: bool) -> alt.Chart:
    """Transparent background so the chart sits on the page; text colour follows the theme."""
    text_colour = LIGHT_TEXT_COLOUR if light else DARK_TEXT_COLOUR
    return (
        chart.properties(height=CHART_HEIGHT)
        .configure(background="transparent")
        .configure_view(stroke=None)
        .configure_axis(labelColor=text_colour, titleColor=text_colour)
        .configure_legend(labelColor=text_colour, titleColor=text_colour)
    )


def donut_chart(status_df: pd.DataFrame, light: bool = False) -> alt.Chart:
    chart = (
        alt.Chart(status_df)
        .mark_arc(innerRadius=60)
        .encode(
            theta=alt.Theta("count:Q"),
            color=alt.Color("status:N", legend=alt.Legend(title=None)),
            tooltip=["status:N", "count:Q"],
        )
    )
    return _styled(chart, light)


def role_bar_chart(roles_df: pd.DataFrame, light: bool = False) -> alt.Chart:
    chart = (
        alt.Chart(roles_df)
        .mark_bar(color=ACCENT_COLOUR)
        .encode(
            x=alt.X("count:Q", title="Applications", axis=alt.Axis(tickMinStep=1, format="d")),
            y=alt.Y("role:N", sort="-x", title=None),
            tooltip=["role:N", "count:Q"],
        )
    )
    return _styled(chart, light)


def render_dashboard(tracker_path: str = "data/applications.json") -> None:
    applications = ApplicationTracker(tracker_path).list_applications()
    if not applications:
        st.info(EMPTY_MESSAGE)
        return

    stats = summarise(applications)
    light = is_light_mode()
    kpi_total, kpi_average, kpi_active, kpi_positive = st.columns(4)
    kpi_total.metric("Applications", stats["total"])
    kpi_average.metric("Average match", f'{stats["average_percent"]}%')
    kpi_active.metric("Active", stats["active"])
    kpi_positive.metric("Interviews & offers", stats["positive"])

    status_col, roles_col = st.columns(2, gap="large")
    with status_col:
        st.markdown("**Application status**")
        st.altair_chart(donut_chart(status_counts(applications), light=light))
    with roles_col:
        st.markdown("**Top job roles**")
        roles_df = top_roles(applications)
        if roles_df.empty:
            st.caption("Role names appear here once a job title is found.")
        else:
            st.altair_chart(role_bar_chart(roles_df, light=light))

    st.markdown("**Applications over time**")
    trend_df = daily_counts(applications)
    if trend_df.empty:
        st.caption("The trend appears once applications have a saved date.")
    else:
        st.line_chart(trend_df.set_index("date"))
