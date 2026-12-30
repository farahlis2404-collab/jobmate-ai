"""Visual theme for the Streamlit UI: deep navy background with glowing blue accents."""

import streamlit as st

PRIMARY_BLUE = "#F97316"
ACCENT_CYAN = "#FBBF24"
BORDER_COLOR = "rgba(253, 186, 116, 0.22)"
PANEL_BG = "rgba(255, 247, 237, 0.06)"
TEXT_MUTED = "#D9C7B8"

THEME_CSS = f"""
<style>
html, body, [class*="css"] {{
    font-family: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
}}

[data-testid="stAppViewContainer"] {{
    background:
        radial-gradient(900px 500px at 12% -10%, rgba(249, 115, 22, 0.34), transparent 60%),
        radial-gradient(700px 420px at 95% 5%, rgba(251, 191, 36, 0.14), transparent 60%),
        linear-gradient(180deg, #2B1A11 0%, #24160E 100%);
}}
[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ padding-top: 1.5rem; padding-bottom: 3rem; max-width: 1180px; }}

h1, h2, h3, h4 {{ color: #FFF7ED; letter-spacing: -0.02em; }}

/* Top navigation bar */
.jm-nav {{
    display: flex; justify-content: space-between; align-items: center;
    padding: 0.75rem 1.25rem; margin-bottom: 2.5rem;
    border: 1px solid {BORDER_COLOR}; border-radius: 14px;
    background: rgba(255, 247, 237, 0.07);
}}
.jm-brand {{ font-weight: 800; font-size: 1.1rem; color: #FDF2E9; }}
.jm-brand span {{ color: {ACCENT_CYAN}; }}
.jm-logo {{
    display: inline-flex; align-items: center; justify-content: center;
    width: 28px; height: 28px; margin-right: 0.5rem; border-radius: 8px;
    background: linear-gradient(135deg, #FFF7ED, #FDBA74); color: #7C2D12; font-size: 0.95rem;
}}
.jm-nav-tag {{ color: {TEXT_MUTED}; font-size: 0.85rem; }}

/* Hero */
.jm-badge {{
    display: inline-block; padding: 6px 12px; border-radius: 999px;
    background: rgba(234, 88, 12, 0.14); border: 1px solid {BORDER_COLOR};
    color: #FDBA74; font-size: 0.8rem; font-weight: 600;
}}
.jm-hero-title {{
    font-size: clamp(2.2rem, 4.5vw, 3.4rem); font-weight: 800;
    line-height: 1.1; color: #FFF7ED; margin: 1.1rem 0 0.9rem 0;
}}
.jm-hero-compact {{ font-size: clamp(1.6rem, 3vw, 2.2rem); margin: 0.6rem 0 0.3rem 0; }}
.jm-grad {{
    background: linear-gradient(90deg, #FDBA74, {ACCENT_CYAN});
    -webkit-background-clip: text; background-clip: text; color: transparent;
}}
.jm-hero-sub {{ color: {TEXT_MUTED}; font-size: 1.05rem; line-height: 1.65; max-width: 540px; }}

/* Glass cards */
.jm-card {{
    background: {PANEL_BG}; border: 1px solid {BORDER_COLOR}; border-radius: 18px;
    padding: 1.5rem; box-shadow: 0 20px 60px rgba(2, 6, 23, 0.6), inset 0 1px 0 rgba(255, 255, 255, 0.04);
}}
.jm-card-title {{ color: #FDF2E9; font-weight: 700; font-size: 1.05rem; margin-bottom: 0.6rem; }}
.jm-step {{
    display: flex; gap: 0.85rem; align-items: flex-start;
    padding: 0.8rem 0; border-bottom: 1px solid rgba(214, 190, 170, 0.14);
}}
.jm-step:last-child {{ border-bottom: none; }}
.jm-step-num {{
    min-width: 2rem; height: 2rem; border-radius: 10px;
    display: flex; align-items: center; justify-content: center;
    background: linear-gradient(135deg, #F97316, {ACCENT_CYAN});
    color: white; font-weight: 700; font-size: 0.9rem;
}}
.jm-step-title {{ color: #FDF2E9; font-weight: 600; }}
.jm-step-desc {{ color: {TEXT_MUTED}; font-size: 0.88rem; }}

.jm-section-label {{
    color: {ACCENT_CYAN}; font-size: 0.75rem; font-weight: 700;
    letter-spacing: 0.12em; text-transform: uppercase; margin-bottom: 0.25rem;
}}
.jm-section-sub {{ color: {TEXT_MUTED}; margin-bottom: 1.25rem; }}

/* Tabs as a pill navigation */
[role="tablist"] {{
    gap: 0.4rem; background: rgba(255, 247, 237, 0.07);
    border: 1px solid {BORDER_COLOR}; border-radius: 14px; padding: 0.35rem;
}}
[data-testid="stTab"] {{
    border-radius: 10px; padding: 0.5rem 1rem;
    color: {TEXT_MUTED}; background: transparent;
}}
[data-testid="stTab"][aria-selected="true"] {{
    background: linear-gradient(135deg, #EA580C, #F59E0B); color: white;
}}
[role="tablist"] [data-baseweb="tab-highlight"], [role="tablist"] [data-baseweb="tab-border"] {{ display: none; }}

/* Buttons */
.stButton > button, .stDownloadButton > button {{
    border-radius: 10px; border: 1px solid {BORDER_COLOR};
    background: rgba(255, 247, 237, 0.09); color: #FDF2E9; font-weight: 600;
    transition: all 0.2s ease;
}}
.stButton > button:hover, .stDownloadButton > button:hover {{
    border-color: {ACCENT_CYAN}; color: white;
    box-shadow: 0 0 18px rgba(251, 146, 60, 0.35);
}}
.stButton > button[kind="primary"] {{
    background: linear-gradient(135deg, #EA580C, #F59E0B); border: none;
}}

/* Metrics */
[data-testid="stMetric"] {{
    background: {PANEL_BG}; border: 1px solid {BORDER_COLOR};
    border-radius: 16px; padding: 1rem 1.2rem;
}}
[data-testid="stMetricLabel"] p {{ color: {TEXT_MUTED}; }}
[data-testid="stMetricValue"] {{ color: #FFF7ED; }}

/* Inputs, expanders, tables, alerts */
[data-testid="stExpander"] {{
    background: {PANEL_BG}; border: 1px solid {BORDER_COLOR}; border-radius: 14px;
}}
[data-baseweb="input"], [data-baseweb="textarea"], [data-baseweb="select"] > div {{
    background: rgba(255, 247, 237, 0.07) !important; border-radius: 10px !important;
}}
[data-testid="stDataFrame"] {{ border-radius: 14px; overflow: hidden; border: 1px solid {BORDER_COLOR}; }}

/* Job Finder: form steps and result cards */
.jm-ring {{
    --ring-color: {PRIMARY_BLUE};
    width: 132px; height: 132px; border-radius: 50%; flex-shrink: 0;
    display: flex; align-items: center; justify-content: center;
}}
.jm-ring-strong {{ --ring-color: #34D399; }}
.jm-ring-fair {{ --ring-color: #FBBF24; }}
.jm-ring-weak {{ --ring-color: #F87171; }}
.jm-ring-inner {{
    width: 106px; height: 106px; border-radius: 50%; background: #2B1A11;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
}}
.jm-ring-value {{ font-size: 1.8rem; font-weight: 800; color: #FFF7ED; line-height: 1; }}
.jm-ring-unit {{ font-size: 0.75rem; color: {TEXT_MUTED}; text-transform: uppercase; letter-spacing: 0.08em; }}
.jm-result-hero {{ display: flex; gap: 1.5rem; align-items: center; margin: 1rem 0; }}
.jm-result-meta {{ flex: 1; min-width: 0; }}
.jm-chips {{ display: flex; flex-wrap: wrap; gap: 0.45rem; margin-bottom: 0.9rem; }}
.jm-chip {{
    padding: 4px 10px; border-radius: 999px; font-size: 0.82rem; color: #E7DCD3;
    background: rgba(234, 88, 12, 0.12); border: 1px solid {BORDER_COLOR};
}}
.jm-chip b {{ color: {ACCENT_CYAN}; font-weight: 600; }}
.jm-stat-row {{ display: flex; flex-wrap: wrap; gap: 0.6rem; }}
.jm-stat {{ font-size: 0.85rem; color: {TEXT_MUTED}; }}
.jm-stat b {{ color: #34D399; }}
.jm-stat-warn b {{ color: #FBBF24; }}
.jm-list-card ul {{ margin: 0; padding-left: 1.1rem; color: #E7DCD3; line-height: 1.6; }}
.jm-list-card li {{ margin-bottom: 0.35rem; }}
.jm-list-card li.jm-empty {{ color: {TEXT_MUTED}; font-style: italic; list-style: none; margin-left: -1.1rem; }}
.jm-list-good {{ border-left: 3px solid #34D399; }}
.jm-list-gap {{ border-left: 3px solid #FBBF24; }}
.jm-next-action {{ border-left: 3px solid #FBBF24; margin-bottom: 1rem; }}
.jm-next-text {{ color: #FDF2E9; font-size: 1.05rem; margin-bottom: 0.3rem; }}
.jm-count {{
    display: inline-block; margin-left: 0.4rem; padding: 0 8px; border-radius: 999px;
    font-size: 0.75rem; background: rgba(214, 190, 170, 0.16); color: {TEXT_MUTED};
}}
.jm-positioning p {{ color: #E7DCD3; line-height: 1.65; margin: 0; white-space: pre-line; }}
.jm-positioning {{ margin-top: 1rem; }}

/* Application Tracker */
.jm-summary {{ display: flex; flex-wrap: wrap; align-items: center; gap: 0.9rem 1.2rem; margin: 0.5rem 0 1rem 0; }}
.jm-summary-chips {{ margin: 0; }}
.jm-app-title {{ color: #FFF7ED; font-weight: 700; }}
.jm-app-sub {{ color: {TEXT_MUTED}; font-size: 0.85rem; }}
.jm-score-pill {{
    display: inline-block; padding: 4px 12px; border-radius: 999px; font-weight: 700;
    background: rgba(52, 211, 153, 0.12); color: #34D399; border: 1px solid rgba(52, 211, 153, 0.3);
}}

.jm-footer {{
    text-align: center; color: #A8978A; font-size: 0.85rem;
    margin-top: 3rem; padding-top: 1.5rem; border-top: 1px solid rgba(214, 190, 170, 0.14);
}}
.jm-side-brand {{
    font-weight: 800; font-size: 1.15rem; color: #FDF2E9; padding: 0.5rem 0 1rem 0;
}}
/* Wide sidebar: brand, labelled menu sections, user card with sign out at the bottom */
[data-testid="stSidebar"][aria-expanded="true"] {{ min-width: 250px !important; max-width: 250px !important; }}
[data-testid="stSidebarCollapseButton"] button, [data-testid="stExpandSidebarButton"] {{
    color: #FDF2E9 !important; background: transparent !important; border: none !important; box-shadow: none !important;
}}
[data-testid="stSidebarUserContent"] {{
    height: 100%; padding: 1.25rem 1rem; display: flex; flex-direction: column;
}}
.jm-side-head {{ display: flex; align-items: center; gap: 0.6rem; margin: 0.25rem 0 1.5rem 0.25rem; }}
.jm-side-head b {{ font-size: 1.05rem; color: #FDF2E9; }}
.jm-side-logo {{
    width: 32px; height: 32px; border-radius: 9px; display: inline-flex; align-items: center; justify-content: center;
    background: linear-gradient(135deg, #FFF7ED, #FDBA74); color: #7C2D12; font-weight: 800;
}}
.jm-side-section {{
    font-size: 0.72rem; font-weight: 700; letter-spacing: 0.12em; text-transform: uppercase;
    color: #A8978A; margin: 1.1rem 0 0.4rem 0.25rem;
}}
.st-key-sidebar_nav, .st-key-sidebar_nav_tools {{ display: flex; flex-direction: column; gap: 0.3rem; }}
.st-key-sidebar_nav [data-testid="stElementContainer"], .st-key-sidebar_nav_tools [data-testid="stElementContainer"] {{ width: 100% !important; }}
.st-key-sidebar_nav button, .st-key-sidebar_nav_tools button {{
    width: 100% !important; justify-content: flex-start !important; height: 42px !important; min-height: 42px !important;
    padding: 0 0.85rem !important; border-radius: 12px !important; font-size: 0.95rem !important; font-weight: 500 !important;
    border: 1px solid transparent !important; background: transparent !important; box-shadow: none !important;
    color: #E7DCD3 !important; text-align: left !important;
}}
.st-key-sidebar_nav button p, .st-key-sidebar_nav_tools button p {{ text-align: left !important; margin: 0 !important; }}
.st-key-sidebar_nav button:hover, .st-key-sidebar_nav_tools button:hover {{ background: rgba(255, 247, 237, 0.06) !important; }}
.st-key-sidebar_nav button[kind="primary"], .st-key-sidebar_nav_tools button[kind="primary"] {{
    background: rgba(255, 247, 237, 0.1) !important; color: #FFF7ED !important; font-weight: 700 !important;
    border-color: rgba(253, 186, 116, 0.45) !important;
}}
.st-key-sidebar_bottom {{ margin-top: auto; display: flex; flex-direction: column; gap: 0.6rem; }}
.jm-side-user {{
    display: flex; align-items: center; gap: 0.65rem; padding: 0.7rem;
    border-radius: 14px; border: 1px solid rgba(253, 186, 116, 0.22); background: rgba(255, 247, 237, 0.05);
}}
.jm-side-avatar {{
    width: 34px; height: 34px; border-radius: 50%; flex-shrink: 0; display: flex; align-items: center; justify-content: center;
    background: linear-gradient(135deg, #EA580C, #F59E0B); color: white; font-weight: 700;
}}
.jm-side-name {{ font-size: 0.8rem; color: #A8978A; }}
.jm-side-email {{ font-size: 0.88rem; color: #FDF2E9; word-break: break-all; }}
.st-key-sidebar_bottom [data-testid="stElementContainer"] {{ width: 100% !important; }}
.st-key-sidebar_bottom button {{ width: 100% !important; border-radius: 12px !important; margin-top: 0.6rem !important; }}
.st-key-sidebar_nav button > div, .st-key-sidebar_nav_tools button > div {{ width: 100%; justify-content: flex-start !important; }}
.jm-side-email {{ overflow-wrap: anywhere; }}
/* Sliding sun / moon theme switch: a pill track with a knob that holds the icon */
.st-key-theme_slider button {{
    position: relative; width: 60px !important; min-width: 60px !important;
    height: 30px !important; min-height: 30px !important; padding: 0 !important;
    border-radius: 999px !important; border: none !important; font-size: 0 !important;
    color: transparent !important; background: #E9E4DC !important;
    box-shadow: inset 0 2px 6px rgba(20, 17, 15, 0.12) !important;
}}
.st-key-theme_slider button[kind="primary"] {{
    background: #2E1E15 !important; box-shadow: inset 0 2px 8px rgba(0, 0, 0, 0.5) !important;
}}
.st-key-theme_slider button::before {{
    content: ""; position: absolute; top: 3px; left: 3px; width: 24px; height: 24px;
    border-radius: 50%; background-color: #FFFFFF; box-shadow: 0 2px 6px rgba(20, 17, 15, 0.2);
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23F59E0B' stroke-width='2' stroke-linecap='round'%3E%3Ccircle cx='12' cy='12' r='4'/%3E%3Cpath d='M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4'/%3E%3C/svg%3E");
    background-repeat: no-repeat; background-position: center; background-size: 15px 15px;
    transition: transform 0.25s ease, background-color 0.25s ease;
}}
.st-key-theme_slider button[kind="primary"]::before {{
    transform: translateX(30px); background-color: #4A3328;
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='%23E5E7EB'%3E%3Cpath d='M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z'/%3E%3C/svg%3E");
}}
.st-key-theme_slider button p {{ display: none !important; }}
.st-key-theme_slider [data-testid="stElementContainer"] {{ display: flex; justify-content: flex-end; width: 100%; }}
.st-key-theme_slider button:hover {{ box-shadow: inset 0 2px 6px rgba(20, 17, 15, 0.12) !important; }}
/* One corner-radius scale across the app: controls 10px, containers 14px */
:root {{ --jm-radius-sm: 10px; --jm-radius-md: 14px; }}
.stButton > button, [data-testid="stFormSubmitButton"] > button, .stDownloadButton > button {{
    border-radius: var(--jm-radius-sm) !important;
}}
[data-baseweb="input"], [data-baseweb="textarea"], [data-baseweb="select"] > div,
[data-testid="stTextInputRootElement"] {{
    border-radius: var(--jm-radius-sm) !important;
}}
.jm-card, [data-testid="stExpander"], [data-testid="stMetric"],
[data-testid="stVerticalBlockBorderWrapper"], [data-testid="stAlert"] {{
    border-radius: var(--jm-radius-md) !important;
}}
[data-testid="stVegaLiteChart"], [data-testid="stArrowVegaLiteChart"], .vega-embed {{
    background: transparent !important; border: none !important; box-shadow: none !important;
}}
</style>
"""


THEME_TOGGLE_KEY = "theme_light"

# Applied on top of THEME_CSS when light mode is on. Plain string (not an f-string),
# so single braces are fine. Class rules sit under .block-container so they beat the generic text rules.
LIGHT_THEME_CSS = """
<style>
html body [data-testid="stAppViewContainer"] { background: #F7F4EF !important; }
html body [data-testid="stHeader"] { background: #F7F4EF !important; }
html body [data-testid="stHeader"] *, html body [data-testid="stToolbar"] * { color: #14110F !important; }
html body [data-testid="stSidebar"] { background: #FFFFFF !important; border-right: 1px solid rgba(20, 17, 15, 0.08); }
html body [data-testid="stSidebar"] * { color: #14110F !important; }
html body [data-testid="stAppViewContainer"] p, html body [data-testid="stAppViewContainer"] label,
html body [data-testid="stAppViewContainer"] li, html body [data-testid="stAppViewContainer"] h1,
html body [data-testid="stAppViewContainer"] h2, html body [data-testid="stAppViewContainer"] h3 { color: #14110F; }
html body [data-testid="stCaptionContainer"] { color: #5B5249 !important; }
html body [data-testid="stMetricValue"] { color: #14110F !important; }
html body [data-testid="stMetricLabel"] p { color: #5B5249 !important; }
html body [data-testid="stExpander"] svg { fill: #14110F !important; color: #14110F !important; }
html body [data-testid="stMetric"], html body [data-testid="stExpander"], html body [data-testid="stAlert"] {
    background: #FFFFFF !important; border-color: rgba(20, 17, 15, 0.1) !important;
}
html body [data-testid="stAlert"] * { color: #14110F !important; }
html body [data-baseweb="input"], html body [data-baseweb="textarea"], html body [data-baseweb="select"] > div,
html body [data-testid="stTextInputRootElement"] { background: #FFFFFF !important; }
html body [data-baseweb="input"] input, html body textarea, html body [data-baseweb="select"] div {
    color: #14110F !important; -webkit-text-fill-color: #14110F !important;
}
html body .stButton > button:not([kind="primary"]) {
    background: #FFFFFF !important; color: #14110F !important; border-color: rgba(20, 17, 15, 0.15) !important;
}
html body .stButton > button[kind="primary"] { color: #FFFFFF !important; }
html body [data-testid="stTab"] { color: #5B5249 !important; }
html body [data-testid="stTab"][aria-selected="true"] { color: #FFFFFF !important; }
html body [data-baseweb="popover"] ul, html body [data-baseweb="menu"] { background: #FFFFFF !important; }
html body [data-baseweb="popover"] li, html body [data-baseweb="menu"] li { color: #14110F !important; }
html body .block-container .jm-nav, html body .block-container .jm-card, html body .block-container [role="tablist"] {
    background: #FFFFFF !important; border-color: rgba(20, 17, 15, 0.1) !important;
    box-shadow: 0 8px 24px rgba(20, 17, 15, 0.06) !important;
}
html body .block-container .jm-brand, html body .block-container .jm-card-title,
html body .block-container .jm-hero-title, html body .block-container .jm-ring-value,
html body .block-container .jm-app-title, html body .block-container .jm-positioning p,
html body .block-container .jm-list-card li, html body .block-container .jm-step-title { color: #14110F !important; }
html body .block-container .jm-hero-sub, html body .block-container .jm-section-sub,
html body .block-container .jm-stat, html body .block-container .jm-step-desc,
html body .block-container .jm-ring-unit, html body .block-container .jm-app-sub,
html body .block-container .jm-nav-tag, html body .block-container .jm-footer { color: #5B5249 !important; }
html body .block-container .jm-section-label, html body .block-container .jm-badge,
html body .block-container .jm-chip b { color: #C2410C !important; }
html body .block-container .jm-chip { background: #FFF1E6 !important; color: #14110F !important; }
html body .block-container .jm-next-text { color: #14110F !important; }
html body .block-container .jm-ring-inner { background: #FFFFFF !important; }
html body .block-container .jm-count { color: #5B5249 !important; background: rgba(20, 17, 15, 0.08) !important; }
html body .block-container .jm-list-card ul { color: #14110F !important; }
html body .block-container .jm-footer { border-top-color: rgba(20, 17, 15, 0.1) !important; }
</style>
"""


def is_light_mode() -> bool:
    return bool(st.session_state.get(THEME_TOGGLE_KEY, False))


def set_light_mode(light: bool) -> None:
    st.session_state[THEME_TOGGLE_KEY] = light


THEME_SWITCH_KEY = "theme_switch_btn"


def render_theme_toggle() -> None:
    """A sliding sun/moon switch. The button's type tells the CSS which mode is on."""
    light = is_light_mode()
    with st.container(key="theme_slider"):
        st.button(
            "Switch theme",
            key=THEME_SWITCH_KEY,
            help="Switch between light and dark mode",
            type="secondary" if light else "primary",
            on_click=set_light_mode,
            args=(not light,),
        )


def apply_theme() -> None:
    """Inject the global dark theme CSS, plus the light overrides when light mode is on."""
    st.markdown(THEME_CSS, unsafe_allow_html=True)
    if is_light_mode():
        st.markdown(LIGHT_THEME_CSS, unsafe_allow_html=True)
