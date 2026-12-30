"""Landing page shown before sign-in. Its buttons open the sign-in or sign-up page."""

import streamlit as st

from src.utils.demo_mode import is_demo_mode

VIEW_KEY = "entry_view"
VIEW_LANDING = "landing"
VIEW_SIGNIN = "signin"
VIEW_SIGNUP = "signup"

LANDING_CSS = """
<style>
html body [data-testid="stAppViewContainer"] {
    background: #F7F4EF !important;
}
html body [data-testid="stHeader"] { background: transparent; }
html body .block-container { max-width: 1180px; padding-top: 1.2rem; }

.jm-land-brand { font-weight: 800; font-size: 1.15rem; color: #14110F; }
.jm-land-brand span { color: #EA580C; }
.jm-land-logo {
    display: inline-flex; align-items: center; justify-content: center;
    width: 30px; height: 30px; margin-right: 0.5rem; border-radius: 9px;
    background: #14110F; color: #FDBA74; font-size: 1rem;
}
.jm-land-pill {
    display: inline-flex; align-items: center; gap: 8px; padding: 5px 12px 5px 5px;
    border-radius: 999px; background: #FFFFFF; border: 1px solid #E7DED3;
    color: #5B5249; font-size: 0.82rem; font-weight: 600;
}
.jm-land-pill b {
    background: #EA580C; color: #FFFFFF; border-radius: 999px; padding: 2px 9px; font-weight: 700;
}
html body .jm-land-h1 {
    font-size: clamp(2.6rem, 5vw, 4.1rem); line-height: 1.02; font-weight: 800;
    color: #14110F; letter-spacing: -0.03em; margin: 1rem 0;
}
html body .jm-land-h1 em { font-style: normal; color: #EA580C; }
.jm-land-sub { color: #5B5249; font-size: 1.1rem; line-height: 1.6; max-width: 520px; }

.jm-land-art { position: relative; width: 100%; max-width: 460px; margin-left: auto; }
.jm-land-art svg { width: 100%; height: auto; display: block; }
.jm-land-float {
    position: absolute; background: #FFFFFF; border: 1px solid #ECE4D9; border-radius: 16px;
    padding: 0.8rem 1rem; box-shadow: 0 18px 40px rgba(60, 40, 20, 0.12); min-width: 170px;
}
.jm-land-float .label { color: #8A7F74; font-size: 0.78rem; }
.jm-land-float .value { color: #14110F; font-size: 1.5rem; font-weight: 800; }
.jm-land-float .tag { color: #EA580C; font-size: 0.78rem; font-weight: 600; }
.jm-land-float-top { top: 6%; left: -4%; }
.jm-land-float-bottom { bottom: 6%; right: -2%; }

.jm-land-feature {
    background: #FFFFFF; border: 1px solid #ECE4D9; border-radius: 18px;
    padding: 1.3rem 1.4rem; height: 100%;
}
.jm-land-feature .num {
    width: 32px; height: 32px; border-radius: 10px; background: #FFF1E6; color: #EA580C;
    display: flex; align-items: center; justify-content: center; font-weight: 800; margin-bottom: 0.8rem;
}
.jm-land-feature h4 { color: #14110F; font-size: 1.05rem; margin: 0 0 0.4rem 0; }
.jm-land-feature p { color: #5B5249; font-size: 0.92rem; line-height: 1.55; margin: 0; }


@keyframes jmRise {
    from { opacity: 0; transform: translateY(14px); }
    to { opacity: 1; transform: translateY(0); }
}
@keyframes jmFloat {
    0%, 100% { transform: translateY(0); }
    50% { transform: translateY(-10px); }
}
@keyframes jmSpin {
    to { transform: rotate(360deg); }
}
.jm-land-pill, .jm-land-h1, .jm-land-sub {
    animation: jmRise 0.7s ease-out both;
}
.jm-land-h1 { animation-delay: 0.1s; }
.jm-land-sub { animation-delay: 0.2s; }
.jm-land-art svg { animation: jmFloat 7s ease-in-out infinite; }
.jm-land-art svg .jm-orbit { transform-origin: 200px 215px; animation: jmSpin 40s linear infinite; }
.jm-land-float-top { animation: jmFloat 6s ease-in-out infinite; }
.jm-land-float-bottom { animation: jmFloat 8s ease-in-out -2s infinite; }
.jm-land-feature {
    animation: jmRise 0.7s ease-out both;
    transition: transform 0.25s ease, box-shadow 0.25s ease;
}
.jm-land-feature:hover { transform: translateY(-4px); box-shadow: 0 16px 34px rgba(60, 40, 20, 0.10); }
div[data-testid="stColumn"]:nth-child(1) .jm-land-feature { animation-delay: 0.3s; }
div[data-testid="stColumn"]:nth-child(2) .jm-land-feature { animation-delay: 0.42s; }
div[data-testid="stColumn"]:nth-child(3) .jm-land-feature { animation-delay: 0.54s; }
@media (prefers-reduced-motion: reduce) {
    .jm-land-pill, .jm-land-h1, .jm-land-sub, .jm-land-feature,
    .jm-land-art svg, .jm-land-art svg .jm-orbit,
    .jm-land-float-top, .jm-land-float-bottom { animation: none !important; }
}

.st-key-land_primary button, .st-key-land_nav_start button {
    background: #14110F !important; color: #FFFFFF !important; border: none !important;
    border-radius: 999px !important; padding: 0.55rem 1.3rem !important; font-weight: 600 !important;
}
.st-key-land_secondary button, .st-key-land_nav_signin button {
    background: #FFFFFF !important; color: #14110F !important;
    border: 1px solid #D9CFC2 !important; border-radius: 999px !important;
    padding: 0.55rem 1.3rem !important; font-weight: 600 !important;
}
.st-key-auth_submit button {
    background: #14110F !important; color: #FFFFFF !important; border: none !important;
    border-radius: 999px !important; padding: 0.6rem 1.3rem !important; font-weight: 600 !important;
    width: 100%;
}
.st-key-auth_card {
    background: #FFFFFF !important; border: 1px solid #ECE4D9 !important; border-radius: 22px !important;
    box-shadow: 0 24px 50px rgba(60, 40, 20, 0.10);
}
.jm-auth-title { font-size: 1.7rem; font-weight: 800; color: #14110F; letter-spacing: -0.02em; margin: 0; }
.jm-auth-sub { color: #5B5249; font-size: 0.95rem; margin: 0.3rem 0 1rem 0; }
html body .st-key-auth_card, html body .st-key-auth_card * { color: #14110F; }
html body .st-key-auth_card h2.jm-auth-title, html body .st-key-auth_card p.jm-auth-sub { color: #14110F; }
html body .st-key-auth_card p.jm-auth-sub { color: #5B5249; }
html body .st-key-auth_card [data-testid="stWidgetLabel"] p { color: #14110F !important; font-weight: 600; }
html body .st-key-auth_card input {
    background: #FFF7ED !important; color: #14110F !important;
    -webkit-text-fill-color: #14110F !important; caret-color: #EA580C;
}
html body .st-key-auth_card [data-baseweb="input"] {
    background: #FFF7ED !important; border: 1px solid #FDBA74 !important; border-radius: 12px !important;
}
html body .st-key-auth_card [data-baseweb="input"]:focus-within { border-color: #EA580C !important; }
html body .st-key-auth_card [data-baseweb="input"] button svg { fill: #14110F; }
html body .st-key-auth_card button[kind="secondary"] {
    background: #FFFFFF !important; color: #EA580C !important; border: 1px solid #EA580C !important;
}
html body .st-key-auth_card button[kind="secondary"] p { color: #EA580C !important; }
html body .st-key-auth_card button[kind="secondary"]:hover { background: #FFF1E6 !important; }
html body .st-key-auth_card [data-testid="stAlert"] { background: #FFFFFF !important; border: 1px solid #FDBA74 !important; }
html body .st-key-auth_card [data-testid="stAlert"] p, html body .st-key-auth_card [data-testid="stAlert"] * { color: #14110F !important; }
html body .st-key-auth_card [data-testid="stAlert"] div { background-color: transparent !important; }
html body .st-key-auth_card .st-key-auth_submit button, html body .st-key-auth_card .st-key-auth_submit button * { color: #FFFFFF !important; }
html body .st-key-auth_card [data-testid="stTextInputRootElement"] {
    background: #FFF7ED !important; border: 1px solid #FDBA74 !important; border-radius: 12px !important;
}
html body .st-key-auth_card [data-testid="stTextInput"] [data-baseweb="input"] div { background: transparent !important; }
html body .st-key-auth_card [data-testid="stTextInput"] button { background: transparent !important; }
html body .st-key-auth_card [data-testid="stTextInput"] button svg { fill: #14110F !important; color: #14110F !important; }
html body .st-key-auth_back button, html body .st-key-auth_back button p {
    background: #FFFFFF !important; color: #14110F !important; border: 1px solid #FDBA74 !important;
}
.st-key-land_primary button:hover, .st-key-land_nav_start button:hover {
    box-shadow: 0 8px 22px rgba(20, 17, 15, 0.18) !important; color: #FFFFFF !important;
}
</style>
"""

FEATURES = (
    ("Read any job post", "Paste the job description or pick a saved file. The app pulls out the role, skills, and requirements."),
    ("See where you fit", "Get a match score with clear strengths and gaps, so you know what to highlight."),
    ("Track every application", "Save each job, update its status, and search your past applications later."),
)


def go_to(view: str) -> None:
    st.session_state[VIEW_KEY] = view


def _hero_art_html() -> str:
    return (
        '<div class="jm-land-art">'
        '<svg viewBox="0 0 400 420" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
        '<defs><radialGradient id="jmOrb" cx="50%" cy="42%" r="58%">'
        '<stop offset="0%" stop-color="#FFEDD5"/>'
        '<stop offset="42%" stop-color="#FDBA74"/>'
        '<stop offset="100%" stop-color="#EA580C"/>'
        '</radialGradient></defs>'
        '<circle cx="200" cy="215" r="160" fill="#FFF1E6"/>'
        '<circle cx="200" cy="215" r="128" fill="url(#jmOrb)"/>'
        '<circle class="jm-orbit" cx="200" cy="215" r="92" fill="none" stroke="#FFF7ED" stroke-opacity="0.55" stroke-width="2" stroke-dasharray="6 10"/>'
        '<circle cx="200" cy="215" r="58" fill="none" stroke="#FFF7ED" stroke-opacity="0.35" stroke-width="2"/>'
        '<path d="M200 165 Q208 207 250 215 Q208 223 200 265 Q192 223 150 215 Q192 207 200 165 Z" fill="#FFF7ED"/>'
        '</svg>'
        '<div class="jm-land-float jm-land-float-top">'
        '<div class="label">Match score</div><div class="value">74%</div>'
        '<div class="tag">Strong fit</div></div>'
        '<div class="jm-land-float jm-land-float-bottom">'
        '<div class="label">Gaps to address</div><div class="value">3</div>'
        '<div class="tag">With suggestions</div></div>'
        '</div>'
    )


def _render_nav() -> None:
    brand_col, _spacer, signin_col, start_col = st.columns([3, 3, 1.2, 1.5], vertical_alignment="center")
    with brand_col:
        st.markdown(
            '<div class="jm-land-brand"><span class="jm-land-logo">✦</span>JobMate<span>AI</span></div>',
            unsafe_allow_html=True,
        )
    with signin_col:
        with st.container(key="land_nav_signin"):
            st.button("Log in", on_click=go_to, args=(VIEW_SIGNIN,), key="land_nav_signin_btn")
    with start_col:
        with st.container(key="land_nav_start"):
            # In demo mode this button enters the shared demo account (see render_entry).
            start_label = "Try the demo" if is_demo_mode() else "Get started"
            st.button(start_label, on_click=go_to, args=(VIEW_SIGNUP,), key="land_nav_start_btn")


def _render_hero() -> None:
    text_col, art_col = st.columns([1.1, 1], gap="large")
    with text_col:
        st.markdown(
            '<span class="jm-land-pill"><b>NEW</b>AI job search, explained</span>'
            '<h1 class="jm-land-h1">Find jobs that <em>fit</em> you, faster.</h1>'
            '<p class="jm-land-sub">Paste a job post, compare it with your profile, and see your strengths '
            'and gaps before you apply.</p>',
            unsafe_allow_html=True,
        )
    with art_col:
        st.markdown(_hero_art_html(), unsafe_allow_html=True)


def _render_features() -> None:
    st.write("")
    columns = st.columns(len(FEATURES), gap="medium")
    for number, (column, (title, body)) in enumerate(zip(columns, FEATURES), start=1):
        with column:
            st.markdown(
                '<div class="jm-land-feature">'
                f'<div class="num">{number}</div>'
                f'<h4>{title}</h4>'
                f'<p>{body}</p>'
                '</div>',
                unsafe_allow_html=True,
            )


def render_landing() -> None:
    """Draw the landing page. Its buttons switch to the sign-in or sign-up page."""
    st.markdown(LANDING_CSS, unsafe_allow_html=True)
    _render_nav()
    st.write("")
    _render_hero()
    _render_features()
