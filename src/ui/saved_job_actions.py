"""Save-a-job actions shared by Saved Jobs and Job Finder, including the duplicate confirmation."""

import streamlit as st

from src.services.user_library import PossibleDuplicateError, list_saved_jobs, remove_saved_job, save_job
from src.ui.owner_context import current_owner

FLASH_KEY = "saved_job_flash"
PENDING_KEY = "saved_job_pending"
ALREADY_SAVED_MESSAGE = "This job is already in your saved list."
CONFIRM_LABEL = "Save as a different job"
CANCEL_LABEL = "Cancel"
DUPLICATE_WARNING = (
    "You already saved a job with the same company and role, and it has no link to tell them apart. "
    "Is this a different opportunity?"
)


def _flash(kind: str, message: str, source: str) -> None:
    st.session_state[FLASH_KEY] = (source, kind, message)


def _save(payload: dict, source: str, confirm_different: bool) -> None:
    owner = current_owner()
    before = len(list_saved_jobs(owner))
    try:
        save_job(owner, confirm_different=confirm_different, **payload)
    except ValueError as error:
        _flash("error", str(error), source)
        return
    except PossibleDuplicateError as error:
        st.session_state[PENDING_KEY] = {"source": source, "payload": payload, "matches": error.matches}
        return
    if len(list_saved_jobs(owner)) == before:
        _flash("info", ALREADY_SAVED_MESSAGE, source)
    else:
        _flash("success", f"Saved {payload['role']} at {payload['company']}.", source)


def attempt_save(payload: dict, source: str) -> None:
    """Save a posting, or hold it and ask the user when it may duplicate a saved job without a link.

    payload holds company, role, source_url and jd_text. Call render_save_feedback afterwards.
    """
    _save(payload, source, confirm_different=False)


def remove_saved(job_id: int, source: str) -> None:
    """Callback for a Remove button: unsave this account's job."""
    if remove_saved_job(current_owner(), job_id):
        _flash("success", "Removed from your saved jobs.", source)
    else:
        _flash("error", "That saved job was not found.", source)


def _confirm_pending() -> None:
    pending = st.session_state.pop(PENDING_KEY)
    _save(pending["payload"], pending["source"], confirm_different=True)


def _cancel_pending() -> None:
    pending = st.session_state.pop(PENDING_KEY)
    _flash("info", "Not saved. Your saved list is unchanged.", pending["source"])


def _render_pending(source: str) -> None:
    pending = st.session_state.get(PENDING_KEY)
    if not pending or pending["source"] != source:
        return
    listed = "\n".join(f"- {job['role']} · {job['company']}" for job in pending["matches"])
    st.warning(f"{DUPLICATE_WARNING}\n\n{listed}")
    confirm_col, cancel_col, _spacer = st.columns([2, 1, 3])
    with confirm_col:
        st.button(CONFIRM_LABEL, key=f"{source}_confirm_different", on_click=_confirm_pending)
    with cancel_col:
        st.button(CANCEL_LABEL, key=f"{source}_cancel_different", on_click=_cancel_pending)


def render_save_feedback(source: str) -> None:
    """Show the last result for this source, and the duplicate question if one is waiting."""
    flash = st.session_state.get(FLASH_KEY)
    if flash and flash[0] == source:
        st.session_state.pop(FLASH_KEY)
        getattr(st, flash[1])(flash[2])
    _render_pending(source)
