"""Streamlit authentication UI. NOT wired into main.py until RLS is ready.

This module only handles sign-in state. It must not be treated as authorization
to access companies or as permission to use the server-secret client.
"""
import streamlit as st
from auth_client import sign_in, get_user_client


AUTH_KEYS = ("auth_access_token", "auth_refresh_token", "auth_user_id", "auth_email")


def _clear_auth_state():
    for key in AUTH_KEYS:
        st.session_state.pop(key, None)
    # Do not retain company-specific information across accounts.
    for key in (
        "company_id", "company_data", "financial_data",
        "company_analysis_result", "financial_analysis_result",
    ):
        st.session_state.pop(key, None)


def render_login():
    st.subheader("직원 로그인")
    st.caption("Supabase에서 초대·인증된 직원 계정으로 로그인합니다.")
    with st.form("employee_sign_in"):
        email = st.text_input("이메일", autocomplete="email")
        password = st.text_input("비밀번호", type="password")
        submitted = st.form_submit_button("로그인", use_container_width=True)
    if submitted:
        if not email.strip() or not password:
            st.warning("이메일과 비밀번호를 입력해 주세요.")
            return False
        try:
            result = sign_in(email, password)
            _clear_auth_state()
            st.session_state["auth_access_token"] = result.session.access_token
            st.session_state["auth_refresh_token"] = result.session.refresh_token
            st.session_state["auth_user_id"] = str(result.user.id)
            st.session_state["auth_email"] = result.user.email or email.strip()
            st.rerun()
        except Exception:
            st.error("로그인하지 못했습니다. 계정 상태와 비밀번호를 확인해 주세요.")
    return False


def get_current_user_client():
    access = st.session_state.get("auth_access_token")
    refresh = st.session_state.get("auth_refresh_token")
    if not access or not refresh:
        return None
    try:
        client = get_user_client(access, refresh)
        user_response = client.auth.get_user()
        user = user_response.user
        if not user or str(user.id) != st.session_state.get("auth_user_id"):
            _clear_auth_state()
            return None
        # set_session may refresh expired tokens; retain rotated credentials.
        session = client.auth.get_session()
        if session:
            st.session_state["auth_access_token"] = session.access_token
            st.session_state["auth_refresh_token"] = session.refresh_token
        return client
    except Exception:
        _clear_auth_state()
        return None


def render_logout():
    if st.button("로그아웃"):
        # Invalidate the refresh token when possible; always clear local state.
        try:
            client = get_current_user_client()
            if client:
                client.auth.sign_out()
        finally:
            _clear_auth_state()
            st.rerun()
