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
    """Return only the current authenticated user's RLS-scoped client.

    Never reuse a service-role client, global cached client, or an anonymous
    client for access to enterprise records.
    """
    from auth_ui import get_current_user_client
    user_client = get_current_user_client()
    if user_client is None:
        raise PermissionError("로그인이 필요합니다. 비로그인 체험은 DB에 접근할 수 없습니다.")
    return user_client


def clear_supabase_session():
    """Clear obsolete cached clients from earlier versions."""
    st.session_state.pop("_supabase_client", None)
    st.session_state.pop("_supabase_client_identity", None)
