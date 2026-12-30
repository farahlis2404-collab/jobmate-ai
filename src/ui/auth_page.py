"""Sign-in and sign-up pages, and the router that decides what a signed-out visitor sees."""

import streamlit as st

from src.auth.users import create_account, normalise_email, verify_login
from src.utils.demo_mode import DEMO_EMAIL, is_demo_mode
from src.ui.landing import (
    LANDING_CSS,
    VIEW_KEY,
    VIEW_LANDING,
    VIEW_SIGNIN,
    VIEW_SIGNUP,
    go_to,
    render_landing,
)

SIGNED_IN_KEY = "signed_in_email"
NOTICE_KEY = "auth_notice"
INCORRECT_LOGIN_MESSAGE = "Email or password is incorrect."
ACCOUNT_CREATED_MESSAGE = "Account created. Please log in with your new email and password."


def is_signed_in() -> bool:
    return bool(st.session_state.get(SIGNED_IN_KEY))


def signed_in_email() -> str:
    return str(st.session_state.get(SIGNED_IN_KEY, ""))


def sign_out() -> None:
    st.session_state.pop(SIGNED_IN_KEY, None)
    st.session_state[VIEW_KEY] = VIEW_LANDING


def _sign_in_as(email: str) -> None:
    st.session_state[SIGNED_IN_KEY] = normalise_email(email)
    st.rerun()


def _render_login_form(show_signup_link: bool = True) -> None:
    notice = st.session_state.pop(NOTICE_KEY, None)
    if notice:
        st.success(notice)

    with st.form("login_form", clear_on_submit=False, border=False):
        email = st.text_input("Email", key="login_email", placeholder="you@example.com")
        password = st.text_input("Password", type="password", key="login_password")
        submitted = st.form_submit_button("Log in", key="auth_submit")

    if submitted:
        if verify_login(email, password):
            _sign_in_as(email)
        st.error(INCORRECT_LOGIN_MESSAGE)

    if show_signup_link:
        st.markdown('<p class="jm-auth-sub">New here?</p>', unsafe_allow_html=True)
        st.button("Create an account", on_click=go_to, args=(VIEW_SIGNUP,), key="auth_to_signup")


def _render_signup_form() -> None:
    with st.form("signup_form", clear_on_submit=False, border=False):
        email = st.text_input("Email", key="signup_email", placeholder="you@example.com")
        password = st.text_input("Password (at least 8 characters)", type="password", key="signup_password")
        confirm = st.text_input("Confirm password", type="password", key="signup_confirm")
        submitted = st.form_submit_button("Create account", key="auth_submit")

    if submitted:
        if password != confirm:
            st.error("The two passwords do not match.")
            return
        try:
            create_account(email, password)
        except ValueError as error:
            st.error(str(error))
            return
        st.session_state[NOTICE_KEY] = ACCOUNT_CREATED_MESSAGE
        go_to(VIEW_SIGNIN)
        st.rerun()

    st.markdown('<p class="jm-auth-sub">Already have an account?</p>', unsafe_allow_html=True)
    st.button("Log in instead", on_click=go_to, args=(VIEW_SIGNIN,), key="auth_to_signin")


def render_auth_page(view: str) -> None:
    st.markdown(LANDING_CSS, unsafe_allow_html=True)
    with st.container(key="auth_back"):
        st.button("← Back", on_click=go_to, args=(VIEW_LANDING,), key="auth_back_btn")
    st.write("")

    _, card_col, _ = st.columns([1, 1.3, 1])
    with card_col:
        with st.container(key="auth_card", border=True):
            if view == VIEW_SIGNUP:
                st.markdown(
                    '<h2 class="jm-auth-title">Create your account</h2>'
                    '<p class="jm-auth-sub">Keep your profiles and applications in one place.</p>',
                    unsafe_allow_html=True,
                )
                _render_signup_form()
            else:
                st.markdown(
                    '<h2 class="jm-auth-title">Welcome back</h2>'
                    '<p class="jm-auth-sub">Log in to continue to JobMate AI.</p>',
                    unsafe_allow_html=True,
                )
                _render_login_form(show_signup_link=not is_demo_mode())


def _enter_demo() -> None:
    st.session_state[SIGNED_IN_KEY] = DEMO_EMAIL


def render_entry() -> None:
    """Show the landing page, or the sign-in / sign-up page, for a signed-out visitor.

    In demo mode the landing page stays as it is. "Get started" enters the demo account,
    and "Log in" is the owner's password login, with no sign-up.
    """
    view = st.session_state.get(VIEW_KEY, VIEW_LANDING)
    if is_demo_mode() and view == VIEW_SIGNUP:
        _enter_demo()
        st.rerun()

    if view == VIEW_LANDING:
        render_landing()
    else:
        render_auth_page(view)
