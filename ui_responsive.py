"""Responsive financial figures: desktop grid, narrow-screen item cards.

Both views show the exact same provided data. Only CSS switches visibility;
this module never adjusts financial values, queries external APIs, or stores data.
"""
import streamlit as st


def _readable(value):
    return "확인 필요" if value is None or str(value).strip() == "" else str(value)


def render_financial_amounts(rows, *, name, previous_key, current_key, details=()):
    """Render finance values legibly at phone widths without losing exact amounts."""
    with st.container(key=f"financial_amount_desktop_{name}"):
        st.dataframe(rows, hide_index=True, use_container_width=True)
    with st.container(key=f"financial_amount_mobile_{name}"):
        for row in rows:
            with st.container(border=True):
                st.markdown("**" + _readable(row.get("항목")) + "**")
                st.caption(f"{previous_key}: {_readable(row.get(previous_key))}")
                st.markdown(f"**{current_key}: {_readable(row.get(current_key))}**")
                for detail in details:
                    value = row.get(detail)
                    if value is not None and str(value).strip():
                        st.caption(f"{detail}: {value}")
