"""Return a fresh user-scoped Supabase client for business data.

No server-secret client or cross-user cached client is used for page queries.
"""
import streamlit as st
from auth_ui import get_current_user_client


def get_supabase_client():
    client = get_current_user_client()
    if client is None:
        st.error("로그인이 필요합니다.")
        st.stop()
    return client
