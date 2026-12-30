"""Reusable HTML sections for the Streamlit UI.

HTML strings are written without leading indentation: Markdown treats indented
lines as code blocks, which would print the markup instead of rendering it.
"""

import streamlit as st

APP_NAME = "JobMate AI"

HOW_IT_WORKS_STEPS = (
    ("Upload your resume", "Build a structured candidate profile from a PDF or DOCX."),
    ("Analyze a job", "Paste a job description and get a match score with strengths and gaps."),
    ("Track and prepare", "Save applications, generate tailored materials, and search your history."),
)


def render_navbar() -> None:
    st.markdown(
        '<div class="jm-nav">'
        '<div class="jm-brand"><span class="jm-logo">✦</span>JobMate<span>AI</span></div>'
        '<div class="jm-nav-tag">AI Job Application Assistant</div>'
        '</div>',
        unsafe_allow_html=True,
    )


def _steps_markdown() -> str:
    return "\n".join(
        f"{number}. **{title}**: {description}"
        for number, (title, description) in enumerate(HOW_IT_WORKS_STEPS, start=1)
    )


def render_hero() -> None:
    """A short intro that keeps the working form visible on the first screen."""
    st.markdown(
        '<span class="jm-badge">Your AI job search helper</span>'
        '<h1 class="jm-hero-title jm-hero-compact">Find jobs that fit you, '
        '<span class="jm-grad">faster</span></h1>'
        '<p class="jm-hero-sub">Paste a job post, compare it with your profile, and see where you stand.</p>',
        unsafe_allow_html=True,
    )
    with st.expander("How it works"):
        st.markdown(_steps_markdown())


def render_section_header(label: str, subtitle: str) -> None:
    st.markdown(
        f'<div class="jm-section-label">{label}</div>'
        f'<div class="jm-section-sub">{subtitle}</div>',
        unsafe_allow_html=True,
    )


def render_coming_soon(features: tuple[str, ...], phase: str) -> None:
    """Placeholder for a page whose data layer arrives in a later phase. Says so plainly."""
    items = "".join(f"<li>{feature}</li>" for feature in features)
    st.markdown(
        '<div class="jm-card jm-list-card">'
        f'<div class="jm-card-title">Planned for {phase}</div>'
        f'<ul>{items}</ul>'
        '</div>',
        unsafe_allow_html=True,
    )


def render_footer() -> None:
    st.markdown(
        f'<div class="jm-footer">{APP_NAME} · Built with Streamlit</div>',
        unsafe_allow_html=True,
    )
