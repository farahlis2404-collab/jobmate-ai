"""Per-job skills breakdown (F2b) for the signed-in account. Read-only.

Shows the required and preferred skills of one completed analysis, chosen from a selector,
as three lists: matched, partial and missing, each with its evidence.
"""

import json

import pandas as pd
import streamlit as st

from src.services.analysis_history import runs_for

BREAKDOWN_LISTS = (
    ("matched", "Matched: in your listed skills"),
    ("partial", "Partial: described in a project or experience, not listed"),
    ("missing", "Missing: no evidence in your profile"),
)
NO_PROFILE_EVIDENCE = "None found"
RUNS_LIMIT = 200


def parse_breakdown(raw: str) -> dict:
    """Decode the stored breakdown JSON, with every list present even when empty."""
    data = json.loads(raw)
    return {key: data.get(key) or [] for key in ("matched", "partial", "missing", "unclassified")}


def breakdown_rows(items: list[dict]) -> list[dict]:
    return [
        {
            "Skill": item["skill"],
            "Missing as": item["kind"],
            "Evidence in the job post": item["jd_evidence"],
            "Evidence in your profile": item["profile_evidence"] or NO_PROFILE_EVIDENCE,
        }
        for item in items
    ]


def _job_label(run: dict) -> str:
    parsed = json.loads(run["parsed_jd_json"] or "{}")
    company = parsed.get("company") or "Unknown company"
    role = parsed.get("role") or "Unknown role"
    created = run["created_at"]
    stamp = created.date().isoformat() if hasattr(created, "date") else str(created)[:10]
    return f"{company} - {role} ({stamp})"


def _completed_runs(owner_email: str) -> list[dict]:
    return [run for run in runs_for(owner_email, limit=RUNS_LIMIT) if run["status"] == "completed"]


def render_job_breakdown(owner_email: str) -> None:
    st.subheader("Skills for one job")
    runs = _completed_runs(owner_email)
    if not runs:
        st.info("No analyses yet. Run an analysis in Find Jobs to see the skills for each job.")
        return

    labels = [_job_label(run) for run in runs]
    chosen = st.selectbox("Job", options=range(len(runs)), format_func=lambda index: labels[index])
    st.caption(f"Showing: {labels[chosen]}")

    raw = runs[chosen]["skill_breakdown_json"]
    if not raw:
        st.info("Per-job breakdown not available: this analysis ran before F2b.")
        return

    breakdown = parse_breakdown(raw)
    for key, heading in BREAKDOWN_LISTS:
        st.markdown(f"**{heading}**")
        st.dataframe(pd.DataFrame(breakdown_rows(breakdown[key])), use_container_width=True, hide_index=True)
    if breakdown["unclassified"]:
        st.caption(f"{len(breakdown['unclassified'])} requirement sentence(s) had no known skill term and are not classified.")
