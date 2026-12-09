"""Shared presentation components for the AI company diagnosis Streamlit UI.

Presentation only: no backend calls, DB changes, or mutation of financial
results. Escape all user documents and model-generated text before HTML output.
"""
from html import escape
import streamlit as st


def notice_card(title, items, *, kind="check"):
    """A consistent alert card with legible headings and short detail text."""
    if kind not in ("risk", "check", "info"):
        raise ValueError("Unsupported notice kind")
    safe = []
    for item in items or []:
        if isinstance(item, dict):
            label = str(item.get("item") or item.get("title") or item.get("question") or "").strip()
            detail = str(item.get("reason") or item.get("result") or item.get("evidence") or "").strip()
            line = ("<strong>" + escape(label) + "</strong>" if label else "")
            if detail:
                line += (" — " if line else "") + escape(detail)
        else:
            line = escape(str(item or "").strip())
        if line:
            safe.append('<li class="service-notice-item">' + line + '</li>')
    if not safe:
        return False
    symbol = {"risk": "⚠️", "check": "🔎", "info": "ℹ️"}[kind]
    st.markdown(
        '<section class="service-notice service-notice-' + kind + '" role="note">'
        '<div class="service-notice-title">' + symbol + ' ' + escape(str(title)) + '</div>'
        '<ul class="service-notice-list">' + ''.join(safe) + '</ul>'
        '</section>',
        unsafe_allow_html=True,
    )
    return True


def secondary_note(value):
    """Small muted text that is still legible and accessible on mobile."""
    st.markdown(
        '<p class="service-secondary-note">' + escape(str(value)) + '</p>',
        unsafe_allow_html=True,
    )


def global_style():
    """A single visual system shared by landing, upload, analysis and reports."""
    st.markdown("""
<style>
:root { --service-border: rgba(114, 125, 140, .24); }
[data-testid="stMain"] [data-testid="stCaptionContainer"] p,
[data-testid="stMain"] [data-testid="stCaptionContainer"] span,
[data-testid="stMain"] [data-testid="stMarkdownContainer"] p.service-secondary-note {
    font-size: .82rem !important;
    line-height: 1.5 !important;
    color: #667085;
}
[data-testid="stMain"] h1 { letter-spacing: -.025em; }
[data-testid="stMain"] h2, [data-testid="stMain"] h3 {
    letter-spacing: -.018em;
    line-height: 1.4 !important;
}
[data-testid="stMain"] [data-testid="stVerticalBlock"] { row-gap: 1rem; }
[data-testid="stMain"] [data-testid="stExpander"] {
    border: 1px solid var(--service-border);
    border-radius: 12px;
}
[data-testid="stMain"] [data-testid="stExpander"] summary {
    font-weight: 620;
}
[data-testid="stMain"] [data-testid="stForm"] {
    border: 1px solid var(--service-border);
    border-radius: 14px;
}
[data-testid="stMain"] [data-testid="stButton"] button,
[data-testid="stMain"] [data-testid="stFormSubmitButton"] button,
[data-testid="stMain"] [data-testid="stDownloadButton"] button {
    border-radius: 10px;
    font-weight: 600;
    line-height: 1.4;
}
[data-testid="stMain"] [data-testid="stTextInput"] input,
[data-testid="stMain"] [data-testid="stTextArea"] textarea {
    border-radius: 9px;
}
[data-testid="stMain"] [data-testid="stAlert"] {
    border-radius: 12px;
    line-height: 1.5;
}
.service-notice {
    border: 1.5px solid;
    border-radius: 12px;
    padding: 13px 16px;
    margin: 8px 0 14px;
}
.service-notice-risk {
    border-color: #d7424a;
    background: #fff4f4;
    color: #742329;
}
.service-notice-check {
    border-color: #d99c36;
    background: #fff9eb;
    color: #744a13;
}
.service-notice-info {
    border-color: #a1b7cf;
    background: #f5f8fc;
    color: #263f5c;
}
.service-notice-title { font-size: 1rem; font-weight: 730; margin-bottom: .45rem; }
.service-notice-list { margin: 0; padding-left: 1.25rem; }
.service-notice-item {
    font-size: .95rem;
    line-height: 1.55;
    padding: .16rem 0;
    overflow-wrap: anywhere;
}
.service-secondary-note { margin: .35rem 0 .75rem; }
@media (max-width:760px) {
    [data-testid="stMain"] [data-testid="stVerticalBlock"] { row-gap: 1.04rem; }
    [data-testid="stMain"] [data-testid="stCaptionContainer"] p,
    [data-testid="stMain"] [data-testid="stCaptionContainer"] span,
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] p.service-secondary-note {
        font-size: .79rem !important;
        line-height: 1.46 !important;
    }
    .service-notice { padding: 12px 13px; margin: 8px 0 12px; }
    .service-notice-item { font-size: .92rem; }
    [data-testid="stMain"] [data-testid="stExpander"] summary {
        padding-top: .75rem;
        padding-bottom: .75rem;
    }
    [data-testid="stMain"] [data-testid="stButton"] button,
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] button,
    [data-testid="stMain"] [data-testid="stDownloadButton"] button {
        min-height: 44px;
    }
}
@media (prefers-color-scheme: dark) {
    [data-testid="stMain"] [data-testid="stCaptionContainer"] p,
    [data-testid="stMain"] [data-testid="stCaptionContainer"] span,
    [data-testid="stMain"] .service-secondary-note { color: #b6beca; }
    .service-notice-risk { color:#ffe1e4; background:#3b2026; border-color:#e4777e; }
    .service-notice-check { color:#ffebc4; background:#392c1b; border-color:#dbab59; }
    .service-notice-info { color:#d8e8fc; background:#25344a; border-color:#739abf; }
}
</style>
""", unsafe_allow_html=True)
