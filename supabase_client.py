import streamlit as st
from supabase import create_client


def get_supabase_client():
    """Return a per-Streamlit-session client, never a globally cached admin client."""
    if "staff_supabase_client" not in st.session_state:
        st.session_state["staff_supabase_client"] = create_client(
            st.secrets["supabase"]["url"],
            st.secrets["supabase"]["publishable_key"],
        )
    return st.session_state["staff_supabase_client"]


def clear_supabase_client():
    st.session_state.pop("staff_supabase_client", None)
    st.session_state.pop("staff_authenticated", None)
    st.session_state.pop("staff_email", None)
