"""Per-session Supabase Auth and user-scoped database client.

Never use service_role/secret keys in this public Streamlit application.
All database access relies on a logged-in user's JWT plus Supabase RLS.
"""
import streamlit as st
from supabase import create_client


def _public_key():
    settings = st.secrets["supabase"]
    key = str(settings.get("publishable_key", "")).strip()
    if not key or key.startswith("sb_secret_"):
        raise RuntimeError(
            "Supabase publishable_key가 필요합니다. 서비스 역할 키를 사용하지 마세요."
        )
    return key


def create_auth_client():
    return create_client(str(st.secrets["supabase"]["url"]), _public_key())


def login(email: str, password: str):
    client = create_auth_client()
    response = client.auth.sign_in_with_password({"email": email, "password": password})
    if not response.user or not response.session:
        raise RuntimeError("로그인 세션이 생성되지 않았습니다.")
    st.session_state["authenticated_db_client"] = client
    st.session_state["authenticated_user_id"] = str(response.user.id)
    return response.user


def signup(email: str, password: str):
    # 이메일 확인이 필요한 프로젝트라면 확인 메일 발송 후 로그인합니다.
    client = create_auth_client()
    return client.auth.sign_up({"email": email, "password": password})


def get_current_user_id():
    client = st.session_state.get("authenticated_db_client")
    if client is None:
        return None
    try:
        response = client.auth.get_user()
        user = getattr(response, "user", None)
        user_id = str(user.id) if user else None
        if user_id != st.session_state.get("authenticated_user_id"):
            return None
        return user_id
    except Exception:
        return None


def get_supabase_client():
    """Only an authenticated user can access database tables."""
    if not get_current_user_id():
        raise PermissionError("로그인 후 기업자료를 조회하거나 저장할 수 있습니다.")
    return st.session_state["authenticated_db_client"]


def logout():
    client = st.session_state.get("authenticated_db_client")
    if client:
        try:
            client.auth.sign_out()
        except Exception:
            pass
    st.session_state.clear()
