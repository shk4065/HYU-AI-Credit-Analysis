"""Streamlit authentication UI. NOT wired into main.py until RLS is ready.

This module only handles sign-in state. It must not be treated as authorization
to access companies or as permission to use the server-secret client.
"""
import streamlit as st
from auth_client import sign_in, sign_up, get_user_client, request_password_recovery


AUTH_KEYS = ("auth_access_token", "auth_refresh_token", "auth_user_id", "auth_email")
# Clear ephemeral company-upload widgets on logout or account switch. The PDF
# uploader must have an explicit key so that even its in-memory file bytes can
# be discarded; no saved Supabase records are affected.
ACCOUNT_INPUT_KEYS = (
    "company_pdf_uploads", "company_name", "business_type",
    "established_date", "employee_count", "business_registration_number",
    "industry_code", "industry_name", "ksic_search",
    "ksic_verified_selection",
)


def _clear_auth_state():
    """Purge authentication and all data belonging to the previous user."""
    for key in list(st.session_state):
        if (key in AUTH_KEYS
            or key in ACCOUNT_INPUT_KEYS
            or key in ("b_fin_candidate_preview",)
            or key in ("company_id", "company_data", "financial_data",
                       "company_analysis_result", "financial_analysis_result",
                       "inspection_results", "access_mode")
            or key.startswith(("review_opinion_", "report_editor_",
                               "inspection_", "company_", "b_fin_",
                               "c_analysis_source_", "profile_edit_"))):
            st.session_state.pop(key, None)
    # Remove any client from the legacy cached implementation.
    st.session_state.pop("_supabase_client", None)
    st.session_state.pop("_supabase_client_identity", None)
    # Never return a newly signed-out account to the previous sign-up/guest view.
    st.session_state["auth_view"] = "로그인"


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
    """Login-first layout with account-help links below the login form."""
    client = get_current_user_client()
    if client is not None:
        with st.sidebar:
            st.success("로그인됨")
            st.caption(st.session_state.get("auth_email") or "")
            render_logout()
        return "signed_in", client

    with st.sidebar:
        view = st.session_state.get("auth_view", "로그인")
        if view == "로그인":
            render_login()
            st.divider()
            # Three familiar, adjacent account links directly beneath login.
            cols = st.columns(3, gap="small")
            for col, label in zip(cols, ("아이디 찾기", "비밀번호 찾기", "회원가입")):
                with col:
                    if st.button(label, key="auth_link_" + label, use_container_width=True):
                        st.session_state["auth_view"] = label
                        st.rerun()
            st.divider()
            if st.button("비로그인으로 체험하기", use_container_width=True):
                st.session_state["auth_view"] = "비로그인 체험"
                st.rerun()
            return "pending", None

        if view == "비로그인 체험":
            st.info("체험 결과는 Supabase에 저장되지 않습니다.")
            if st.button("로그인으로 돌아가기", key="guest_back_to_login"):
                st.session_state["auth_view"] = "로그인"
                st.rerun()
            return "guest", None

        st.subheader(view)
        if st.button("← 로그인으로 돌아가기", key="auth_return_to_login"):
            st.session_state["auth_view"] = "로그인"
            st.rerun()

        if view == "아이디 찾기":
            st.info("이 서비스에서는 **가입한 이메일 주소가 로그인 아이디**입니다.")
            st.caption("이전에 사용한 이메일의 받은편지함에서 Supabase 인증 메일을 검색해 보세요. "
                       "개인정보 보호를 위해 이름이나 다른 정보로 계정 이메일을 조회하거나 공개하지 않습니다.")
            st.caption("이메일은 기억나지만 비밀번호를 모른다면 '비밀번호 찾기'를 이용하세요.")
            if st.button("비밀번호 찾기로 이동", key="find_id_go_recovery", use_container_width=True):
                st.session_state["auth_view"] = "비밀번호 찾기"
                st.rerun()
            return "pending", None

        if view == "비밀번호 찾기":
            st.caption("가입한 이메일로 비밀번호 변경 링크를 보내드립니다.")
            with st.form("automatic_password_recovery"):
                recovery_email = st.text_input("가입한 이메일", key="recovery_email").strip()
                requested = st.form_submit_button("재설정 이메일 보내기", use_container_width=True)
            if requested:
                if not recovery_email or "@" not in recovery_email:
                    st.warning("올바른 이메일 주소를 입력해 주세요.")
                else:
                    try:
                        request_password_recovery(recovery_email)
                        st.success("계정이 존재하고 발송이 허용된 경우 재설정 메일이 발송됩니다. "
                                   "이메일의 'Reset password'를 클릭하면 새 비밀번호 입력 화면이 열립니다.")
                    except RuntimeError as exc:
                        if str(exc) == "EMAIL_RATE_LIMITED":
                            st.warning("Supabase 기본 메일 발송 한도에 도달했습니다. "
                                       "반복해서 요청하지 마시고 발송 제한이 해제된 후 다시 시도해 주세요.")
                        else:
                            st.error("메일 발송 요청을 처리하지 못했습니다. 설정을 확인해 주세요.")
                    except Exception:
                        st.error("메일 발송에 실패했습니다. 잠시 후 다시 시도하거나 관리자에게 문의해 주세요.")
            st.caption("메일이 없다면 스팸함을 확인해 주세요. 메일의 링크 주소를 복사할 필요는 없습니다.")
            return "pending", None

        if view == "회원가입":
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
