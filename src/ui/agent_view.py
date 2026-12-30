"""Readable display of ReAct steps and the reflection check, for people who are not developers."""

import json

import streamlit as st

EMPTY_TEXT = "_None_"
MAX_LIST_ITEMS = 10


def _label(key: str) -> str:
    return str(key).replace("_", " ").strip().capitalize()


def _format_value(value) -> str:
    if value is None or value == "":
        return EMPTY_TEXT
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, float):
        return f"{value:.2f}"
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _bullet_block(items: list) -> str:
    shown = items[:MAX_LIST_ITEMS]
    lines = [f"- {_format_value(item)}" for item in shown]
    if len(items) > MAX_LIST_ITEMS:
        lines.append(f"- _and {len(items) - MAX_LIST_ITEMS} more_")
    return "\n".join(lines)


def format_fields(data: dict) -> str:
    """Render a dict as 'Label: value' lines, with lists shown as bullets."""
    if not data:
        return EMPTY_TEXT

    parts = []
    for key, value in data.items():
        if isinstance(value, list) and value and all(not isinstance(v, dict) for v in value):
            parts.append(f"**{_label(key)}:**\n{_bullet_block(value)}")
        else:
            parts.append(f"**{_label(key)}:** {_format_value(value)}")
    return "\n\n".join(parts)


def _render_raw(title: str, data) -> None:
    with st.expander(title):
        st.code(json.dumps(data, indent=2, ensure_ascii=False, default=str), language="json")


def render_react_steps(observations: list[dict]) -> None:
    st.subheader("ReAct Step Tracking")
    if not observations:
        st.info("The agent did not run any steps.")
        return

    for number, obs in enumerate(observations, start=1):
        action = obs.get("action", "unknown")
        with st.expander(f"Step {number}: {_label(action)}", expanded=number == 1):
            st.markdown(f"**Thought:** {obs.get('thought') or EMPTY_TEXT}")

            left, right = st.columns(2, gap="large")
            with left:
                st.markdown("**Input**")
                st.markdown(format_fields(obs.get("action_input", {})))
            with right:
                st.markdown("**Result**")
                result = obs.get("observation", {})
                if isinstance(result, dict):
                    st.markdown(format_fields(result))
                else:
                    st.markdown(_format_value(result))

            _render_raw("Raw data for this step", obs)


def render_reflection(reflection: dict) -> None:
    st.subheader("Reflection")
    passed = bool(reflection.get("passed"))
    if passed:
        st.success("The final answer is supported by the tool results.")
    else:
        st.warning("The reflection check found issues. The answer was revised.")

    issues = reflection.get("issues") or []
    if issues:
        st.markdown("**Issues found**")
        st.markdown(_bullet_block(issues))

    revised = reflection.get("revised_answer")
    if revised and not passed:
        st.markdown("**Revised answer**")
        st.markdown(revised)

    _render_raw("Raw reflection data", reflection)
