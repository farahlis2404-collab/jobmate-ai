"""Interview preparation for one analysed job (F3). Nothing is generated until the user presses a button.

Live model calls need two things: demo mode off, and JOBMATE_INTERVIEW_PREP_LIVE=1. Otherwise the
deterministic mock is used, which makes no network call.
"""

import os

import streamlit as st

from src.services.analysis_history import runs_for
from src.services.interview_prep import MOCK_MODEL, Generator, PrepError, PrepNotFound, generate_prep, list_preps, mock_generate
from src.ui.job_skills_view import job_label
from src.utils.demo_mode import is_demo_mode

LIVE_ENV = "JOBMATE_INTERVIEW_PREP_LIVE"
RUNS_LIMIT = 200


def build_generator() -> tuple[Generator, str]:
    """The model to use for this page view. Returns the mock unless live use is switched on explicitly."""
    if is_demo_mode() or os.getenv(LIVE_ENV, "").strip() != "1":
        return mock_generate, MOCK_MODEL
    from src.utils.llm_client import OpenAIClient

    client = OpenAIClient(allow_paid_call=True)
    return (lambda prompt, _prep_input: client.generate_text(prompt)), client.model


def _completed_runs(owner_email: str) -> list[dict]:
    return [run for run in runs_for(owner_email, limit=RUNS_LIMIT) if run["status"] == "completed"]


def _show_questions(row: dict) -> None:
    content = row["content"]
    st.caption(f"Draft generated {row['created_at']} with {row['model']} ({row['prompt_version']}).")
    st.caption("Sections sent to the model: " + ", ".join(content["sections"]))
    if content["truncated"]:
        st.caption("Some analysis or profile text was shortened to fit the size limits.")
    for number, question in enumerate(content["questions"], start=1):
        st.markdown(f"**{number}. {question['type'].title()}:** {question['question']}")
        st.caption(f"Why it is likely: {question['why_asked']}")
        for point in question["answer_outline"]:
            st.markdown(f"- {point}")
        if question["evidence_status"] == "profile":
            st.caption(f"From your profile: {question['profile_evidence']}")
        else:
            st.caption("Gap: no evidence in your profile. Prepare a real example before the interview.")


def render_interview_prep(owner_email: str) -> None:
    st.subheader("Interview questions for one job")
    runs = _completed_runs(owner_email)
    if not runs:
        st.info("No analyses yet. Run an analysis in Find Jobs to prepare for its interview.")
        return

    labels = [job_label(run) for run in runs]
    chosen = st.selectbox("Job", options=range(len(runs)), format_func=lambda index: labels[index])
    run = runs[chosen]
    if run["skill_breakdown_json"] is None:
        st.info("Interview preparation needs a skill breakdown, which this analysis does not have (it ran before F2b).")
        return
    st.caption(f"Showing: {labels[chosen]}")

    generator, model = build_generator()
    if model == MOCK_MODEL:
        st.caption("Mock mode: questions are built from your analysis. No AI call is made.")
    else:
        st.caption(f"Live model ({model}). Each Generate press makes one paid call.")

    stored = list_preps(owner_email, run["id"])
    label = "Regenerate" if stored else "Generate"
    if st.button(label):
        try:
            generate_prep(owner_email, run["id"], generator, model=model, regenerate=bool(stored))
        except PrepNotFound:
            st.error("No such analysis.")
        except PrepError as error:
            st.error(str(error))
        stored = list_preps(owner_email, run["id"])

    if not stored:
        st.caption("Press Generate to create questions for this job. Nothing is generated until then.")
        return
    _show_questions(stored[0])
    if len(stored) > 1:
        st.caption(f"{len(stored) - 1} earlier version(s) kept.")
