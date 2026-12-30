import streamlit as st
from dotenv import load_dotenv
from html import escape

from src.ui.theme import apply_theme, render_theme_toggle
from src.ui.components import render_navbar, render_hero, render_footer
from src.ui.auth_page import is_signed_in, render_entry, sign_out, signed_in_email
from src.utils.demo_mode import is_demo_mode
from src.db.database import init_db
from src.ui.page_views import (
    page_ai_assistant,
    page_dashboard,
    page_job_finder,
    page_profile,
    page_tracker,
)
from src.ui.workspace_pages import (
    page_activity,
    page_interview_prep,
    page_my_profile,
    page_saved_jobs,
    page_settings,
    page_skills_gap,
)

load_dotenv()
init_db()

st.set_page_config(
    page_title="JobMate AI",
    layout="wide",
)


def _nav_item(view, title: str, icon: str, url_path: str, default: bool = False):
    """Return (icon, page) so the sidebar can label the button and link to the page."""
    return icon, st.Page(view, title=title, icon=icon, url_path=url_path, default=default)


# Each page gets its own clean URL, e.g. localhost:8502/applications.
# History lives inside Applications as a tab, so the sidebar keeps 9 items.
WORKSPACE_NAV = (
    _nav_item(page_dashboard, "Overview", "📊", "overview", default=True),
    _nav_item(page_job_finder, "Find Jobs", "🔍", "jobs"),
    _nav_item(page_tracker, "Applications", "📋", "applications"),
    _nav_item(page_saved_jobs, "Saved Jobs", "🔖", "saved-jobs"),
    _nav_item(page_activity, "Activity", "🕒", "activity"),
)
TOOL_NAV = (
    _nav_item(page_profile, "Resume Studio", "📄", "resume"),
    _nav_item(page_ai_assistant, "AI Career Coach", "🤖", "career-coach"),
    _nav_item(page_interview_prep, "Interview Preparation", "🎤", "interview-prep"),
    _nav_item(page_skills_gap, "Skills Gap Analysis", "📈", "skills-gap"),
)
# Reached from the account area at the bottom of the sidebar, not the main menu.
ACCOUNT_NAV = (
    _nav_item(page_my_profile, "My Profile", "👤", "profile"),
    _nav_item(page_settings, "Settings", "⚙️", "settings"),
)

# Registers the pages with their URLs. The default sidebar menu is hidden because
# the app draws its own sidebar buttons below.
current_page = st.navigation(
    [page for _, page in WORKSPACE_NAV + TOOL_NAV + ACCOUNT_NAV],
    position="hidden",
)

apply_theme()
if not is_signed_in():
    render_entry()
    st.stop()

render_navbar()
account_col, theme_col = st.columns([9, 1], vertical_alignment="center")
with account_col:
    st.caption(f"Signed in as {signed_in_email()}")
with theme_col:
    render_theme_toggle()
# The big intro belongs on Find Jobs only; other pages open with their own header.
if current_page.title == "Find Jobs":
    render_hero()
if is_demo_mode():
    st.info(
        "Demo mode: sample data and mock AI for visitors. Resume upload is for the owner account only."
    )
st.write("")


def _render_nav_button(index: int, icon: str, page) -> None:
    is_current = page.title == current_page.title
    clicked = st.button(
        f"{icon}  {page.title}",
        key=f"nav_{index}",
        type="primary" if is_current else "secondary",
    )
    if clicked:
        st.switch_page(page)


with st.sidebar:
    st.markdown(
        '<div class="jm-side-head"><span class="jm-side-logo">✦</span><b>JobMate AI</b></div>',
        unsafe_allow_html=True,
    )
    st.markdown('<div class="jm-side-section">Workspace</div>', unsafe_allow_html=True)
    with st.container(key="sidebar_nav"):
        for index, (icon, page) in enumerate(WORKSPACE_NAV):
            _render_nav_button(index, icon, page)
    st.markdown('<div class="jm-side-section">AI Career Tools</div>', unsafe_allow_html=True)
    with st.container(key="sidebar_nav_tools"):
        for index, (icon, page) in enumerate(TOOL_NAV, start=len(WORKSPACE_NAV)):
            _render_nav_button(index, icon, page)
    with st.container(key="sidebar_bottom"):
        email = signed_in_email()
        st.markdown(
            '<div class="jm-side-user">'
            f'<span class="jm-side-avatar">{escape(email[:1].upper())}</span>'
            '<div><div class="jm-side-name">Signed in</div>'
            f'<div class="jm-side-email">{escape(email)}</div></div></div>',
            unsafe_allow_html=True,
        )
        for index, (icon, page) in enumerate(ACCOUNT_NAV, start=len(WORKSPACE_NAV) + len(TOOL_NAV)):
            _render_nav_button(index, icon, page)
        st.button("Sign out", key="signout_side", on_click=sign_out)

current_page.run()

render_footer()
