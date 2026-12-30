"""Job Finder tab: a three-step input form and result cards for a job analysis."""

from dataclasses import dataclass
from html import escape
from pathlib import Path

import streamlit as st

from src.agents.jd_parser import JDParser
from src.tools.document_export import (
    DOCX_MIME,
    PDF_MIME,
    cover_letter_to_docx,
    cover_letter_to_pdf,
)
from src.services.profiles import profile_names
from src.services.profile_export import export_profile_for_analysis
from src.tools.owner_paths import UPLOAD_ROOT, pasted_jd_path
from src.ui.owner_context import current_owner
from src.ui.saved_job_actions import attempt_save, render_save_feedback
from src.tools.job_search_links import build_job_search_links
from src.utils.llm_client import llm_config_problem

DEFAULT_JD_PATH = "data/sample_jd.txt"
DEFAULT_PROFILE_PATH = "data/candidate_profile.example.json"

SCORE_STRONG_THRESHOLD = 70
SCORE_FAIR_THRESHOLD = 40
PERCENT_SCALE = 100
DEGREES_PER_PERCENT = 3.6

JD_MODE_PASTE = "Paste the job post"
JD_MODE_PATH = "Use a saved file"

JD_PLACEHOLDER = "Copy the whole job advert from the website and paste it here."
JD_HELPER_TEXT = "Include the requirements section for a more accurate match."
SAMPLE_BUTTON_LABEL = "Try a sample job"
RECENT_KEY = "jf_recent"
MAX_RECENT_ANALYSES = 3
NOT_SPECIFIED = "not specified"
TIPS = (
    "Paste the whole post, including the requirements section.",
    "Keep the job title and company name in the text.",
    "Remove website menus and cookie text if you copied from a web page.",
)


def profile_display_name(path: str) -> str:
    """Show 'default-profile.json' as 'Default profile' in dropdowns."""
    readable = Path(path).stem.replace("-", " ").replace("_", " ").strip()
    return readable.capitalize() or path


@dataclass(frozen=True)
class JobFinderInputs:
    jd_path: str | None
    profile_path: str
    use_mock_llm: bool
    generate_cover_letter: bool
    generate_linkedin_message: bool
    generate_resume_bullets: bool
    save_application: bool
    use_llm_matcher: bool
    use_llm_jd_parser: bool


def _step_label(number: int, title: str) -> None:
    st.markdown(
        f'<div class="jm-section-label">Step {number} · {escape(title)}</div>',
        unsafe_allow_html=True,
    )


def jd_preview_items(text: str) -> list[tuple[str, str]]:
    """Quick, rule-based read of a pasted job post: role, company and skill count."""
    parsed = JDParser().parse(text)
    role = "" if parsed.role.lower() == NOT_SPECIFIED else parsed.role
    company = "" if parsed.company.lower() == NOT_SPECIFIED else parsed.company
    return [
        ("Role", role),
        ("Company", company),
        ("Required skills", str(len(parsed.required_skills))),
    ]


def build_recent_entry(result: dict, jd_text: str) -> dict:
    """Keep only what the 'Use again' button needs from a finished analysis."""
    parsed = result["parsed_jd"]
    score = min(max(result["match_result"].match_score, 0.0), 1.0)
    return {
        "role": parsed.role,
        "company": parsed.company,
        "percent": round(score * PERCENT_SCALE),
        "text": jd_text,
    }


def add_recent_entry(recent: list[dict], entry: dict) -> list[dict]:
    """Newest first, capped at MAX_RECENT_ANALYSES. Returns a new list."""
    return [entry, *recent][:MAX_RECENT_ANALYSES]


def remember_analysis(result: dict, jd_path: str) -> None:
    """Record a finished analysis so the user can reopen it from the form."""
    path = Path(jd_path)
    jd_text = path.read_text(encoding="utf-8") if path.is_file() else ""
    st.session_state[RECENT_KEY] = add_recent_entry(
        st.session_state.get(RECENT_KEY, []),
        build_recent_entry(result, jd_text),
    )


def load_sample_into_form() -> None:
    st.session_state["jf_jd_mode"] = JD_MODE_PASTE
    st.session_state["jf_jd_text"] = Path(DEFAULT_JD_PATH).read_text(encoding="utf-8")


def _reuse_recent(index: int) -> None:
    entry = st.session_state[RECENT_KEY][index]
    st.session_state["jf_jd_mode"] = JD_MODE_PASTE
    st.session_state["jf_jd_text"] = entry["text"]


def _render_preview(jd_text: str) -> None:
    st.markdown(
        '<div class="jm-card jm-preview"><div class="jm-card-title">What we found</div>'
        f'{_chips_html(jd_preview_items(jd_text))}</div>',
        unsafe_allow_html=True,
    )


def _render_tips() -> None:
    items = "".join(f"<li>{escape(tip)}</li>" for tip in TIPS)
    st.markdown(
        '<div class="jm-card jm-tips"><div class="jm-card-title">Tips for a good result</div>'
        f'<ul>{items}</ul></div>',
        unsafe_allow_html=True,
    )


def _render_recent() -> None:
    recent = st.session_state.get(RECENT_KEY, [])
    if not recent:
        return
    st.markdown('<div class="jm-section-label">Recent analyses</div>', unsafe_allow_html=True)
    for index, entry in enumerate(recent):
        label_col, button_col = st.columns([3, 1], vertical_alignment="center")
        with label_col:
            st.markdown(
                f'<b>{escape(entry["role"])}</b> · {escape(entry["company"])} · '
                f'{entry["percent"]}% match',
                unsafe_allow_html=True,
            )
        with button_col:
            st.button(
                "Use again",
                key=f"jf_recent_{index}",
                on_click=_reuse_recent,
                args=(index,),
                disabled=not entry["text"],
            )


def save_pasted_jd(owner_email: str, jd_text: str, root: Path | None = None) -> str:
    """Write this account's pasted job text to its own file, so accounts never overwrite each other's."""
    path = pasted_jd_path(owner_email, UPLOAD_ROOT if root is None else root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(jd_text, encoding="utf-8")
    return str(path)


def _resolve_jd_path() -> str | None:
    """Return the JD path to analyse, saving pasted text to disk first."""
    mode = st.radio(
        "Job description source",
        [JD_MODE_PASTE, JD_MODE_PATH],
        index=1,
        horizontal=True,
        key="jf_jd_mode",
        label_visibility="collapsed",
    )

    if mode == JD_MODE_PASTE:
        jd_text = st.text_area(
            "Paste job description",
            height=220,
            placeholder=JD_PLACEHOLDER,
            key="jf_jd_text",
            label_visibility="collapsed",
        )
        st.caption(JD_HELPER_TEXT)
        if not jd_text.strip():
            return None
        _render_preview(jd_text)
        return save_pasted_jd(current_owner(), jd_text)

    return st.text_input(
        "File path",
        value=DEFAULT_JD_PATH,
        key="jf_jd_path",
        label_visibility="collapsed",
    )


def _resolve_profile_path(override: str) -> str:
    """Use the override path when given, otherwise the selected saved profile."""
    if override.strip():
        return override.strip()

    owner = current_owner()
    saved_names = profile_names(owner)
    if not saved_names:
        st.caption("No saved profiles yet. The example profile will be used.")
        return DEFAULT_PROFILE_PATH

    selected_name = st.selectbox(
        "Candidate profile",
        saved_names,
        key="jf_profile",
        label_visibility="collapsed",
    )
    return export_profile_for_analysis(owner, selected_name)


def _render_advanced_options() -> dict[str, bool]:
    with st.expander("Settings (optional)"):
        left, right = st.columns(2)
        with left:
            use_mock_llm = st.checkbox(
                "Demo mode (no AI calls)",
                value=llm_config_problem() is not None,
                help="Shows sample results without calling an AI model. Turned on until your AI key and address are set in .env.",
                key="jf_mock_llm",
            )
            use_llm_matcher = st.checkbox("Use AI for matching (slower)", key="jf_llm_matcher")
            use_llm_jd_parser = st.checkbox("Use AI to read the job post", key="jf_llm_jd")
            save_application = st.checkbox("Save this application", value=True, key="jf_save")
        with right:
            generate_cover_letter = st.checkbox("Write a cover letter", key="jf_cover")
            generate_linkedin_message = st.checkbox("Write a LinkedIn message", key="jf_linkedin")
            generate_resume_bullets = st.checkbox("Suggest resume bullets", key="jf_bullets")
        profile_override = st.text_input(
            "Use a different profile file (optional)",
            key="jf_profile_override",
        )

    return {
        "use_mock_llm": use_mock_llm,
        "use_llm_matcher": use_llm_matcher,
        "use_llm_jd_parser": use_llm_jd_parser,
        "save_application": save_application,
        "generate_cover_letter": generate_cover_letter,
        "generate_linkedin_message": generate_linkedin_message,
        "generate_resume_bullets": generate_resume_bullets,
        "profile_override": profile_override,
    }


def render_job_finder_inputs() -> JobFinderInputs:
    """Draw the three-step form and return the chosen inputs."""
    step_one, step_two = st.columns(2, gap="large")

    with step_one:
        _step_label(1, "Job description")
        st.button(SAMPLE_BUTTON_LABEL, on_click=load_sample_into_form, key="jf_try_sample")
        jd_path = _resolve_jd_path()
        _render_tips()
        _render_recent()

    with step_two:
        _step_label(2, "Candidate profile")
        profile_slot = st.container()

    advanced = _render_advanced_options()

    with profile_slot:
        profile_path = _resolve_profile_path(advanced["profile_override"])

    return JobFinderInputs(
        jd_path=jd_path,
        profile_path=profile_path,
        use_mock_llm=advanced["use_mock_llm"],
        generate_cover_letter=advanced["generate_cover_letter"],
        generate_linkedin_message=advanced["generate_linkedin_message"],
        generate_resume_bullets=advanced["generate_resume_bullets"],
        save_application=advanced["save_application"],
        use_llm_matcher=advanced["use_llm_matcher"],
        use_llm_jd_parser=advanced["use_llm_jd_parser"],
    )


def _score_tone(percent: int) -> str:
    if percent >= SCORE_STRONG_THRESHOLD:
        return "strong"
    if percent >= SCORE_FAIR_THRESHOLD:
        return "fair"
    return "weak"


def _score_ring_html(score: float) -> str:
    """Build a circular score gauge. The score is a 0-1 value from the matcher."""
    percent = round(min(max(score, 0.0), 1.0) * PERCENT_SCALE)
    sweep = round(percent * DEGREES_PER_PERCENT, 1)
    tone = _score_tone(percent)
    return (
        f'<div class="jm-ring jm-ring-{tone}" '
        f'style="background: conic-gradient(var(--ring-color) {sweep}deg, rgba(148,163,184,0.15) 0deg);">'
        '<div class="jm-ring-inner">'
        f'<span class="jm-ring-value">{percent}%</span>'
        '<span class="jm-ring-unit">match</span>'
        '</div></div>'
    )


def _chips_html(items: list[tuple[str, str]]) -> str:
    chips = "".join(
        f'<span class="jm-chip"><b>{escape(label)}</b> {escape(value or "Not specified")}</span>'
        for label, value in items
    )
    return f'<div class="jm-chips">{chips}</div>'


def _render_hero_card(parsed_jd, match_result) -> None:
    ring = _score_ring_html(match_result.match_score)
    chips = _chips_html([
        ("Company", parsed_jd.company),
        ("Role", parsed_jd.role),
        ("Type", parsed_jd.employment_type),
        ("Location", parsed_jd.location),
    ])
    matched = len(match_result.matched_required_skills)
    missing = len(match_result.missing_required_skills)
    st.markdown(
        '<div class="jm-card jm-result-hero">'
        f'{ring}'
        '<div class="jm-result-meta">'
        '<div class="jm-card-title">Analysis result</div>'
        f'{chips}'
        '<div class="jm-stat-row">'
        f'<span class="jm-stat"><b>{matched}</b> required skills matched</span>'
        f'<span class="jm-stat jm-stat-warn"><b>{missing}</b> required skills missing</span>'
        '</div>'
        '</div>'
        '</div>',
        unsafe_allow_html=True,
    )


def _list_card_html(title: str, items: list[str], tone: str, empty_text: str) -> str:
    if items:
        rows = "".join(f"<li>{escape(item)}</li>" for item in items)
    else:
        rows = f'<li class="jm-empty">{escape(empty_text)}</li>'
    return (
        f'<div class="jm-card jm-list-card jm-list-{tone}">'
        f'<div class="jm-card-title">{escape(title)} <span class="jm-count">{len(items)}</span></div>'
        f'<ul>{rows}</ul>'
        '</div>'
    )


def _cover_letter_export_paths(cover_letter_path: str) -> dict[str, Path]:
    """Word and PDF copies saved next to the cover letter markdown file."""
    base = Path(cover_letter_path).with_suffix("")
    return {"docx": base.with_suffix(".docx"), "pdf": base.with_suffix(".pdf")}


def _write_cover_letter_exports(cover_letter_path: str) -> dict[str, bytes]:
    """Build the Word and PDF copies, save them beside the markdown, and return their bytes."""
    letter_text = Path(cover_letter_path).read_text(encoding="utf-8")
    exports = {"docx": cover_letter_to_docx(letter_text), "pdf": cover_letter_to_pdf(letter_text)}
    paths = _cover_letter_export_paths(cover_letter_path)
    for kind, data in exports.items():
        paths[kind].write_bytes(data)
    return exports


def _render_output_files(result: dict) -> None:
    cover_letter_path = result.get("cover_letter_path")
    labelled_paths = [("Match report", result.get("match_report_path"))]
    if cover_letter_path:
        export_paths = _cover_letter_export_paths(cover_letter_path)
        labelled_paths += [
            ("Cover letter", cover_letter_path),
            ("Cover letter (Word)", str(export_paths["docx"])),
            ("Cover letter (PDF)", str(export_paths["pdf"])),
        ]
    else:
        labelled_paths.append(("Cover letter", None))
    labelled_paths += [
        ("LinkedIn message", result.get("linkedin_message_path")),
        ("Resume bullets", result.get("resume_bullets_path")),
    ]
    with st.expander("Output files"):
        for label, path in labelled_paths:
            if path is None:
                st.write(f"{label}: not generated")
            else:
                st.write(f"{label}: `{path}`")


def _render_cover_letter_downloads(result: dict) -> None:
    """Offer the generated cover letter as Word and PDF files."""
    path = result.get("cover_letter_path")
    if not path or not Path(path).is_file():
        return
    exports = _write_cover_letter_exports(path)
    file_stem = f"{Path(path).parent.name}-cover-letter"

    word_col, pdf_col, _spacer = st.columns([1, 1, 3])
    with word_col:
        st.download_button(
            "Download Word (.docx)",
            data=exports["docx"],
            file_name=f"{file_stem}.docx",
            mime=DOCX_MIME,
            key="jf_cover_docx",
        )
    with pdf_col:
        st.download_button(
            "Download PDF",
            data=exports["pdf"],
            file_name=f"{file_stem}.pdf",
            mime=PDF_MIME,
            key="jf_cover_pdf",
        )


LINKEDIN_LOGO_SVG = (
    '<svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true">'
    '<rect width="24" height="24" rx="3" fill="#0A66C2"/>'
    '<path fill="#FFFFFF" d="M5 9.5h2.8V19H5zM6.4 5a1.6 1.6 0 1 1 0 3.2 1.6 1.6 0 0 1 0-3.2z'
    'M10 9.5h2.7v1.3c.4-.7 1.3-1.5 2.7-1.5 2.9 0 3.4 1.9 3.4 4.4V19h-2.8v-4.7c0-1.1 0-2.6-1.6-2.6'
    's-1.8 1.2-1.8 2.5V19H10z"/></svg>'
)
# Placeholder badge, not the official JobStreet logo.
JOBSTREET_LOGO_SVG = (
    '<svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true">'
    '<rect width="24" height="24" rx="5" fill="#2563EB"/>'
    '<text x="12" y="16" text-anchor="middle" font-size="10" font-weight="700" fill="#FFFFFF" '
    'font-family="Arial, sans-serif">JS</text></svg>'
)
SEARCH_LOGO_SVG = {
    "Search LinkedIn": LINKEDIN_LOGO_SVG,
    "Search JobStreet": JOBSTREET_LOGO_SVG,
}


def _search_link_html(label: str, url: str) -> str:
    logo = SEARCH_LOGO_SVG.get(label, "")
    return (
        f'<a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer" '
        'style="display:inline-flex;align-items:center;gap:0.5rem;background:#FFFFFF;'
        'color:#1F2937;border:1px solid #E5E7EB;border-radius:12px;padding:0.55rem 1rem;'
        'font-weight:600;text-decoration:none;margin-right:0.6rem;">'
        f'{logo}<span>{escape(label)}</span></a>'
    )


def _render_search_links(parsed_jd) -> None:
    """Offer one-click searches on job boards for the same role."""
    links = build_job_search_links(parsed_jd.role)
    if not links:
        return

    st.caption(
        "Find similar roles on job boards. Copy any listing you like into the job post box to score it."
    )
    buttons = "".join(_search_link_html(label, url) for label, url in links)
    st.markdown(f'<div style="margin:0.4rem 0 0.8rem;">{buttons}</div>', unsafe_allow_html=True)


SAVE_JOB_LABEL = "Save this job"
SAVE_JOB_UNKNOWN_MESSAGE = "This job post does not name a company or role, so it cannot be saved yet."
JOB_FINDER_SAVE_SOURCE = "job_finder"


def _render_save_job(parsed_jd, jd_path: str | None) -> None:
    """Save the analysed posting to Saved Jobs for the signed-in account."""
    if st.button(SAVE_JOB_LABEL, key="jf_save_job"):
        if NOT_SPECIFIED in (parsed_jd.company.lower(), parsed_jd.role.lower()):
            st.error(SAVE_JOB_UNKNOWN_MESSAGE)
        else:
            path = Path(jd_path) if jd_path else None
            jd_text = path.read_text(encoding="utf-8") if path and path.is_file() else None
            attempt_save(
                {"company": parsed_jd.company, "role": parsed_jd.role, "source_url": None, "jd_text": jd_text},
                JOB_FINDER_SAVE_SOURCE,
            )
    render_save_feedback(JOB_FINDER_SAVE_SOURCE)


def render_job_finder_results(result: dict, jd_path: str | None = None) -> None:
    """Show the score, strengths, gaps, positioning and output files as cards."""
    parsed_jd = result["parsed_jd"]
    match_result = result["match_result"]

    _render_hero_card(parsed_jd, match_result)

    strengths_col, gaps_col = st.columns(2, gap="medium")
    with strengths_col:
        st.markdown(
            _list_card_html("Strengths", match_result.strengths, "good", "No strengths recorded."),
            unsafe_allow_html=True,
        )
    with gaps_col:
        st.markdown(
            _list_card_html("Gaps", match_result.gaps, "gap", "No gaps found. Nice."),
            unsafe_allow_html=True,
        )

    st.markdown(
        '<div class="jm-card jm-positioning">'
        '<div class="jm-card-title">Positioning summary</div>'
        f'<p>{escape(match_result.positioning_summary)}</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    _render_search_links(parsed_jd)
    _render_save_job(parsed_jd, jd_path)
    _render_cover_letter_downloads(result)
    _render_output_files(result)
