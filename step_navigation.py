"""Large, inline next-step navigation for the four-step Streamlit flow.

This is a UI-only helper: it never auto-runs an analysis, submits a form or
writes to Supabase. Callers decide when a stage is actually ready.
"""
import streamlit as st


def render_next_step(destination: str, *, label: str, key: str) -> None:
    """Show a full-width button that navigates only on an explicit click."""
    with st.container(key=f"next_step_{key}"):
        if st.button(
            f"다음 단계: {label} →",
            key=f"go_next_{key}",
            type="primary",
            use_container_width=True,
        ):
            st.switch_page(destination)
