"""Supabase connection scoped to one Streamlit browser session.

Do not use st.cache_resource for authenticated Supabase clients: cached
instances are shared between users and may leak authentication sessions.
"""
import base64
import json
import streamlit as st
from supabase import create_client


def _is_privileged_key(key: str) -> bool:
    if key.startswith("sb_secret_"):
        return True
    # Legacy service_role keys are JWTs.
    try:
        parts = key.split(".")
        if len(parts) != 3:
            return False
        payload = parts[1] + "=" * (-len(parts[1]) % 4)
        claims = json.loads(base64.urlsafe_b64decode(payload))
        return claims.get("role") == "service_role"
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
        return False


def get_supabase_client():
    """Return a client belonging only to the current Streamlit session."""
    settings = st.secrets["supabase"]
    url = str(settings["url"])
    key = str(settings.get("publishable_key") or settings.get("key") or "")
    if not key:
        raise RuntimeError("Supabase publishable key 설정이 필요합니다.")
    if _is_privileged_key(key):
        raise RuntimeError(
            "사용자용 Supabase 연결에 service_role/secret 키를 사용할 수 없습니다. "
            "publishable key를 Streamlit Secrets에 등록하세요."
        )
    identity = (url, key)
    if st.session_state.get("_supabase_client_identity") != identity:
        st.session_state["_supabase_client"] = create_client(url, key)
        st.session_state["_supabase_client_identity"] = identity
    return st.session_state["_supabase_client"]


def clear_supabase_session():
    """Forget a browser session's client; never clear another user's client."""
    st.session_state.pop("_supabase_client", None)
    st.session_state.pop("_supabase_client_identity", None)
