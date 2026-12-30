"""Skills gap table for the signed-in account. Read-only; shows only that account's completed analyses."""

import pandas as pd
import streamlit as st

from src.tools.skills_gap import skills_for_owner

JOB_SEPARATOR = "; "


def skills_rows(rows: list[dict]) -> list[dict]:
    return [
        {
            "Skill": row["skill"],
            "Missing as": row["kind"],
            "Jobs blocked": row["jobs"],
            "Which jobs": JOB_SEPARATOR.join(row["job_titles"]),
        }
        for row in rows
    ]


def render_skills_gap(owner_email: str) -> None:
    st.subheader("Skills blocking your applications")
    rows = skills_for_owner(owner_email)
    if not rows:
        st.info("No analyses yet. Run an analysis in Find Jobs to see which skills keep coming up as missing.")
        return
    st.dataframe(pd.DataFrame(skills_rows(rows)), use_container_width=True, hide_index=True)
