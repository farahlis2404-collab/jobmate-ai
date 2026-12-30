"""Read-only list of the signed-in account's previous job analysis runs."""

import pandas as pd
import streamlit as st

from src.services.analysis_history import runs_for

RUNS_LIMIT = 20
NO_SCORE = ""


def run_rows(runs: list[dict]) -> list[dict]:
    """One display row per run, newest first, as the history service returns them."""
    return [
        {
            "When": (run.get("created_at") or "")[:16],
            "Status": run.get("status") or "",
            "Match": NO_SCORE if run.get("match_score") is None else f"{run['match_score']:.0f}%",
            "Linked to tracked application": "yes" if run.get("application_id") is not None else "no",
            "Error": run.get("error") or "",
        }
        for run in runs
    ]


def render_previous_runs(owner_email: str) -> None:
    st.subheader("Previous analysis runs")
    rows = run_rows(runs_for(owner_email, limit=RUNS_LIMIT))
    if not rows:
        st.info("No analysis runs yet. Each analysis you run in Job Finder is listed here.")
        return
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
