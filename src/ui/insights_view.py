"""Past applications panels: gaps that repeat across reports, and applications waiting for a reply."""

from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from src.tools.application_insights import FOLLOW_UP_DAYS, recurring_gaps, waiting_too_long
from src.ui.dashboard_view import NOT_SPECIFIED

MIN_JOBS_FOR_REPEAT = 2
TOP_GAPS = 5


def _saved_report_texts(reports_dir: Path) -> list[str]:
    """Match reports of one account only. The caller passes that account's folder."""
    return [path.read_text(encoding="utf-8") for path in sorted(Path(reports_dir).glob("*/match_report.md"))]


def _repeated_gap_rows(reports_dir: Path) -> list[dict]:
    return [
        {"Gap": gap, "Jobs": count}
        for gap, count in recurring_gaps(_saved_report_texts(reports_dir), top=TOP_GAPS)
        if count >= MIN_JOBS_FOR_REPEAT
    ]


def _waiting_rows(applications: list[dict]) -> list[dict]:
    return [
        {
            "Company": app.get("company") or NOT_SPECIFIED,
            "Role": app.get("role") or NOT_SPECIFIED,
            "Applied on": (app.get("created_at") or NOT_SPECIFIED)[:10],
        }
        for app in waiting_too_long(applications, datetime.now())
    ]


def render_insights(applications: list[dict], reports_dir: str | Path) -> None:
    st.subheader("Gaps that keep coming up")
    gap_rows = _repeated_gap_rows(Path(reports_dir))
    if gap_rows:
        st.dataframe(pd.DataFrame(gap_rows), width="stretch", hide_index=True)
    else:
        st.info("No gap appears in more than one saved report yet. Analyse more jobs to see patterns.")

    st.subheader("Waiting for a reply")
    waiting_rows = _waiting_rows(applications)
    if waiting_rows:
        st.dataframe(pd.DataFrame(waiting_rows), width="stretch", hide_index=True)
    else:
        st.info(f"No application has been waiting more than {FOLLOW_UP_DAYS} days.")
