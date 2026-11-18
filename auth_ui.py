"""Streamlit authentication UI. NOT wired into main.py until RLS is ready.

This module only handles sign-in state. It must not be treated as authorization
to access companies or as permission to use the server-secret client.
"""
import streamlit as st
from auth_client import sign_in, sign_up, get_user_client, request_password_recovery, reset_password_with_email_code


AUTH_KEYS = ("auth_access_token", "auth_refresh_token", "auth_user_id", "auth_email")


def _clear_auth_state():
    """Purge authentication and all data belonging to the previous user."""
    for key in list(st.session_state):
        if (key in AUTH_KEYS
            or key in ("company_id", "company_data", "financial_data",
                       "company_analysis_result", "financial_analysis_result",
                       "inspection_results", "access_mode")
            or key.startswith(("review_opinion_", "report_editor_",
                               "inspection_", "company_"))):
            st.session_state.pop(key, None)
    # Remove any client from the legacy cached implementation.
    st.session_state.pop("_supabase_client", None)
    st.session_state.pop("_supabase_client_identity", None)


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


def render_auth_choice():
    """Prepare login/signup/guest choice for a future protected main.py.

    Call only after owner-based RLS and guest no-save paths are implemented.
    Returns ('signed_in', client), ('guest', None), or ('pending', None).
    """
    client = get_current_user_client()
    if client is not None:
        with st.sidebar:
            st.success("로그인됨")
            st.caption(st.session_state.get("auth_email") or "")
            render_logout()
        return "signed_in", client

    with st.sidebar:
        mode = st.radio("이용 방식", ("로그인", "회원가입", "비밀번호 찾기", "비로그인 체험"))
        if mode == "비로그인 체험":
            st.info("체험 결과는 Supabase에 저장되지 않습니다.")
            return "guest", None
        if mode == "로그인":
            render_login()
            return "pending", None

        if mode == "비밀번호 찾기":
            st.caption("가입한 이메일로 복구 코드를 받은 뒤 새 비밀번호를 설정하세요.")
            with st.form("password_recovery_request"):
                recovery_email = st.text_input("가입한 이메일", key="recovery_email").strip()
                requested = st.form_submit_button("복구 이메일 보내기")
            if requested:
                if not recovery_email or "@" not in recovery_email:
                    st.warning("올바른 이메일 주소를 입력해 주세요.")
                else:
                    try:
                        request_password_recovery(recovery_email)
                        st.info("계정이 존재하고 이메일 발송이 허용된 경우 복구 메일이 발송됩니다. 받은편지함과 스팸함을 확인해 주세요.")
                    except Exception:
                        st.error("메일 발송 요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.")

            with st.form("password_recovery_confirm"):
                code = st.text_input("이메일의 6자리 복구 코드", max_chars=6, key="recovery_code").strip()
                new_password = st.text_input("새 비밀번호 (8자 이상)", type="password", key="new_recovery_password")
                password_confirm = st.text_input("새 비밀번호 확인", type="password", key="confirm_recovery_password")
                recovered = st.form_submit_button("비밀번호 재설정")
            if recovered:
                email = st.session_state.get("recovery_email", "").strip()
                if not email or not (code.isdigit() and len(code) == 6):
                    st.warning("가입 이메일과 정확한 6자리 복구 코드를 입력해 주세요.")
                elif len(new_password) < 8:
                    st.warning("새 비밀번호는 8자 이상이어야 합니다.")
                elif new_password != password_confirm:
                    st.warning("새 비밀번호가 일치하지 않습니다.")
                else:
                    try:
                        reset_password_with_email_code(email, code, new_password)
                        _clear_auth_state()
                        st.success("비밀번호를 변경했습니다. '로그인'으로 이동해 새 비밀번호로 로그인하세요.")
                    except Exception:
                        st.error("재설정에 실패했습니다. 코드가 만료되었거나 잘못되었을 수 있습니다.")
            return "pending", None

        with st.form("register_email"):
            email = st.text_input("이메일", key="register_email_address").strip()
            password = st.text_input("비밀번호", type="password", key="register_password")
            submitted = st.form_submit_button("회원가입")
        if submitted:
            if not email or len(password) < 6:
                st.warning("이메일과 6자 이상의 비밀번호를 입력해 주세요.")
            else:
                try:
                    result = sign_up(email, password)
                    if result.session and result.user:
                        _clear_auth_state()
                        st.session_state["auth_access_token"] = result.session.access_token
                        st.session_state["auth_refresh_token"] = result.session.refresh_token
                        st.session_state["auth_user_id"] = str(result.user.id)
                        st.session_state["auth_email"] = result.user.email or email
                        st.rerun()
                    st.info("이메일 인증 후 로그인해 주세요.")
                except Exception:
                    st.error("회원가입 요청에 실패했습니다. 이메일 또는 설정을 확인해 주세요.")
    return "pending", None
