"""Turn known LLM API failures into short messages for the UI."""

import openai
import streamlit as st

CREDITS_HINTS = ("credit", "quota", "insufficient", "billing")

CREDITS_MESSAGE = (
    "Your API account has no credits left. Add credits at your provider's billing page, "
    "or turn on 'Use mock LLM' to run without the API."
)


def credits_message(error: Exception) -> str | None:
    """Return the short credits message when the error is an out-of-credits rejection, else None."""
    if not isinstance(error, openai.RateLimitError):
        return None

    detail = str(error).lower()
    if any(hint in detail for hint in CREDITS_HINTS):
        return CREDITS_MESSAGE
    return None


def show_failure(title: str, error: Exception) -> None:
    """Show the short credits message when that is the cause; otherwise the title and full traceback."""
    message = credits_message(error)
    if message is not None:
        st.error(message)
        return
    st.error(title)
    st.exception(error)
