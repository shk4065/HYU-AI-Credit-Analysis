
import streamlit as st
from company_selector import render_company_selector
from auth_ui import render_auth_choice
from auth_browser import render_recovery_overlay
from ui_design import global_style

st.set_page_config(
    page_title="AI 기업진단 지원 서비스",
    page_icon="📊",
    layout="wide"
)

render_recovery_overlay()

# Shared mobile-only styling. Scoped data-testid and component keys preserve
# desktop rendering and do not change any Streamlit session or backend logic.
st.markdown(
    """
    <style>
    /* An unmistakable login-or-demo landing, outside the hidden sidebar. */
    .st-key-auth_welcome_choices {
        max-width: 920px;
        margin-left: auto;
        margin-right: auto;
    }
    .st-key-auth_login_panel {
        max-width: 600px;
        margin-left: auto;
        margin-right: auto;
    }

    .st-key-auth_welcome_choices [data-testid="stButton"] button {
        width: 100%;
        min-height: 126px;
        border-radius: 18px;
        padding: 24px 20px;
        font-size: 1.5rem;
        font-weight: 750;
        line-height: 1.4;
        white-space: normal;
        box-shadow: 0 4px 14px rgba(0, 0, 0, 0.07);
    }
    .st-key-auth_welcome_choices [data-testid="stButton"] button p {
        font-size: inherit;
        font-weight: inherit;
        line-height: inherit;
    }
    .st-key-auth_welcome_choices [data-testid="stCaptionContainer"] {
        text-align: center;
    }
    @media screen and (max-width: 760px) {
        .st-key-auth_welcome_choices [data-testid="stHorizontalBlock"] {
            flex-direction: column !important;
            align-items: stretch !important;
        }
        .st-key-auth_welcome_choices [data-testid="stHorizontalBlock"] > * {
            width: 100% !important;
            max-width: 100% !important;
            min-width: 0 !important;
            flex: 1 1 100% !important;
        }
        .st-key-auth_welcome_choices [data-testid="stButton"] button {
            min-height: 106px;
            font-size: 1.32rem;
            padding: 20px 16px;
        }
        .st-key-auth_account_help_links [data-testid="stHorizontalBlock"] {
            flex-direction: column !important;
            align-items: stretch !important;
        }
        .st-key-auth_account_help_links [data-testid="stHorizontalBlock"] > * {
            width: 100% !important;
            max-width: 100% !important;
            min-width: 0 !important;
            flex: 1 1 100% !important;
        }
    }
    /* External survey feedback (2026-12-03): sections felt crowded.
       Apply only to main content, never to sidebar or login navigation.
       Keep form controls together while giving headings and section breaks
       more breathing room on desktop and mobile. */
    [data-testid="stMain"] [data-testid="stVerticalBlock"] {
        row-gap: 1.15rem;
    }
    [data-testid="stMain"] h2,
    [data-testid="stMain"] h3 {
        margin-top: 0.7rem;
        margin-bottom: 0.45rem;
        line-height: 1.45;
    }
    [data-testid="stMain"] [data-testid="stDivider"] {
        margin-top: 0.7rem;
        margin-bottom: 0.7rem;
    }
    [data-testid="stMain"] [data-testid="stExpander"] {
        border-radius: 12px;
    }
    @media screen and (max-width: 760px) {
        [data-testid="stMain"] [data-testid="stVerticalBlock"] {
            row-gap: 1.35rem;
        }
        [data-testid="stMain"] h2,
        [data-testid="stMain"] h3 {
            margin-top: 0.9rem;
            margin-bottom: 0.55rem;
            line-height: 1.5 !important;
        }
        [data-testid="stMain"] [data-testid="stDivider"] {
            margin-top: 0.9rem;
            margin-bottom: 0.9rem;
        }
    }
    /* External tester feedback 2026-12-09: menu and information too small.
       Improve legibility while retaining responsive page flow and controls. */
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
    [data-testid="stSidebar"] [data-testid="stPageLink"] p,
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
        font-size: 0.98rem !important;
        line-height: 1.55 !important;
    }
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] p,
    [data-testid="stMain"] [data-testid="stAlert"] p {
        font-size: 1.02rem;
        line-height: 1.65;
    }
    [data-testid="stMain"] [data-testid="stCaptionContainer"] {
        font-size: 0.91rem !important;
        line-height: 1.5 !important;
    }
    @media screen and (max-width: 760px) {
        [data-testid="stMain"] [data-testid="stMarkdownContainer"] p,
        [data-testid="stMain"] [data-testid="stAlert"] p,
        [data-testid="stMain"] [data-testid="stWidgetLabel"] p {
            font-size: 1.04rem !important;
            line-height: 1.65 !important;
        }
        [data-testid="stMain"] [data-testid="stCaptionContainer"],
        [data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
            font-size: 0.94rem !important;
        }
        [data-testid="stSidebar"] [data-testid="stPageLink"] p,
        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
            font-size: 1.05rem !important;
        }
        [data-testid="stMain"] [data-testid="stButton"] button,
        [data-testid="stMain"] [data-testid="stFormSubmitButton"] button,
        [data-testid="stMain"] [data-testid="stDownloadButton"] button,
        [data-testid="stMain"] [data-testid="stSelectbox"] div,
        [data-testid="stMain"] [data-testid="stTextInput"] input {
            font-size: 1rem !important;
        }
    }
    /* Keep the native Streamlit border and natural content height.
       Only the outer shell sticks; inner elements remain in normal flow. */
    [data-testid="stMain"] { --workflow-bg: #ffffff; --workflow-fg: #20252d; }
    @media (prefers-color-scheme: dark) {
        [data-testid="stMain"] { --workflow-bg: #20242b; --workflow-fg: #f1f3f5; }
    }
    [data-testid="stMain"] .st-key-workflow_sticky_shell,
    [data-testid="stMain"] [data-testid="stLayoutWrapper"]:has(> .st-key-workflow_sticky_shell) {
        position: sticky !important;
        top: 3.5rem;
        z-index: 30;
        align-self: stretch;
        background: var(--workflow-bg, #ffffff) !important;
        isolation: isolate;
        border-radius: 12px;
    }
    [data-testid="stMain"] [data-testid="stLayoutWrapper"]:has(> .st-key-workflow_sticky_shell) > .st-key-workflow_sticky_shell {
        position: relative !important;
        top: auto;
        z-index: auto;
    }
    .st-key-workflow_sticky_shell {
        box-sizing: border-box;
        width: 100%;
        height: auto !important;
        min-height: 0 !important;
        padding: 7px 8px !important;
        flex-shrink: 0 !important;
        max-height: none !important;
        color: var(--workflow-fg, #20252d);
        box-shadow: 0 3px 9px rgba(0,0,0,.10);
    }
    [data-testid="stMain"] .st-key-workflow_sticky_shell [data-testid="stVerticalBlock"],
    [data-testid="stMain"] .st-key-workflow_sticky_shell[data-testid="stVerticalBlock"] {
        row-gap: 6px !important;
        min-height: 0 !important;
    }
    .st-key-workflow_sticky_shell [data-testid="stElementContainer"] {
        position: relative !important;
        flex: 0 0 auto !important;
        height: auto !important;
        min-width: 0;
    }
    .workflow-nav-heading {
        display: block;
        box-sizing: border-box;
        min-height: 0;
        padding-bottom: 3px;
        background: var(--workflow-bg, #ffffff);
        color: var(--workflow-fg, #20252d);
        line-height: 1.5;
    }
    .workflow-progress-top {
        display: flex;
        justify-content: space-between;
        align-items: baseline;
        flex-wrap: wrap;
        gap: .3rem;
        font-size: .96rem;
    }
    .workflow-progress-top span { font-size: .78rem; }
    .workflow-company {
        display: block;
        margin-top: 3px;
        margin-bottom: 0;
        padding: 2px 6px;
        border-left: 3px solid #84292f;
        line-height: 1.5;
        overflow-wrap: anywhere;
    }
    .workflow-company span { margin-right: .45rem; font-size: .85rem; }
    .workflow-company strong { font-size: .98rem; }
    .st-key-workflow_stage_links {
        box-sizing: border-box;
        width: 100% !important;
        max-width: 310px !important;
        margin: 0 auto !important;
        padding: 0 6px !important;
        min-height: 0 !important;
    }
    [data-testid="stMain"] .st-key-workflow_stage_links[data-testid="stVerticalBlock"],
    [data-testid="stMain"] .st-key-workflow_stage_links [data-testid="stVerticalBlock"] {
        row-gap: 6px !important;
    }
    .st-key-workflow_stage_links [data-testid="stHorizontalBlock"] {
        display: grid !important;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        align-items: stretch !important;
        justify-content: center !important;
        column-gap: 12px !important;
        row-gap: 6px !important;
        min-height: 44px !important;
        height: auto !important;
    }
    .st-key-workflow_stage_links [data-testid="stHorizontalBlock"] > * {
        width: 100% !important;
        min-width: 0 !important;
        max-width: none !important;
        min-height: 44px !important;
    }
    .st-key-workflow_stage_links [data-testid="stPageLink"] {
        border: 1px solid rgba(125,132,145,.32);
        border-radius: 9px;
        background: var(--workflow-bg, #ffffff);
        min-height: 44px;
        width: 100% !important;
        max-width: 136px !important;
        margin: 0 auto !important;
        box-sizing: border-box;
    }
    .st-key-workflow_stage_links [data-testid="stPageLink"] a {
        min-height: 44px;
        padding: .18rem .25rem !important;
        justify-content: center;
        align-items: center;
        box-sizing: border-box;
    }
    .st-key-workflow_stage_links [data-testid="stPageLink"] a svg { display: none; }
    .st-key-workflow_stage_links [data-testid="stPageLink"] p,
    .st-key-workflow_stage_links [data-testid="stPageLink"] span {
        font-size: .82rem !important;
        line-height: 1.45 !important;
        margin: 0 !important;
        white-space: nowrap !important;
        overflow-wrap: normal !important;
        word-break: keep-all !important;
        text-align: center;
    }
    .st-key-workflow_stage_links [data-testid="stPageLink"] a[aria-current="page"] {
        background: rgba(132,41,47,.10);
        box-shadow: inset 0 0 0 1px #84292f;
    }
    .st-key-workflow_sticky_shell .workflow-nav-detail {
        display: block;
        box-sizing: border-box;
        height: auto !important;
        min-height: 0;
        margin: 0;
        padding: 0;
        background: var(--workflow-bg, #ffffff) !important;
    }
    .st-key-workflow_sticky_shell .workflow-detail {
        display: block;
        box-sizing: border-box;
        min-height: 0;
        padding: 4px 4px 2px;
        border-top: 1px solid rgba(125,132,145,.23);
        background: var(--workflow-bg, #ffffff);
        color: var(--workflow-fg, #20252d);
        font-size: 1rem;
        line-height: 1.55;
        overflow-wrap: anywhere;
        word-break: keep-all;
    }
    .st-key-workflow_sticky_shell .workflow-detail strong {
        display: block;
        font-size: 1.12rem !important;
        line-height: 1.3 !important;
        font-weight: 700;
    }
    .st-key-workflow_sticky_shell .workflow-detail span {
        display: block;
        margin-top: 2px;
        font-size: .98rem !important;
        line-height: 1.3 !important;
    }
    @media (max-width:340px) {
        .st-key-workflow_stage_links { padding-left: 0 !important; padding-right: 0 !important; }
        .st-key-workflow_stage_links [data-testid="stPageLink"] p,
        .st-key-workflow_stage_links [data-testid="stPageLink"] span { font-size: .74rem !important; }
    }
    @media (max-width:290px) {
        .st-key-workflow_stage_links [data-testid="stHorizontalBlock"] {
            grid-template-columns: minmax(0, 1fr);
        }
    }
    /* Cap the sticky panel itself, not the main page. For very short screens
       or long company names, scrolling inside the panel keeps every link usable. */
    @media (max-width:760px), (max-height:640px) {
        [data-testid="stMain"] .st-key-workflow_sticky_shell {
            max-height: 33vh !important;
            max-height: 33dvh !important;
            overflow-y: auto !important;
            overflow-x: hidden !important;
            overscroll-behavior-y: contain;
            scrollbar-width: thin;
        }
    }
    /* Next-stage actions are obvious buttons instead of sidebar links. */
    [class*="st-key-next_step_"] [data-testid="stButton"] button {
        min-height: 64px;
        width: 100%;
        font-size: 1.15rem;
        font-weight: 750;
        line-height: 1.4;
        padding: 14px 20px;
        border-radius: 14px;
        white-space: normal;
        margin-top: 8px;
        margin-bottom: 8px;
    }
    /* Finance grids are efficient on desktop; phones show the same values
       as vertical cards, avoiding tiny horizontal-scrolling tables. */
    [class*="st-key-financial_amount_mobile_"] { display: none !important; }
    @media screen and (max-width: 760px) {
        [data-testid="stMainBlockContainer"] {
            padding-left: 0.85rem !important;
            padding-right: 0.85rem !important;
            padding-top: 1rem !important;
            max-width: 100% !important;
        }
        [data-testid="stMain"] h1 {
            font-size: clamp(1.4rem, 6vw, 1.85rem) !important;
            line-height: 1.3 !important;
        }
        [data-testid="stMain"] h2, [data-testid="stMain"] h3 {
            font-size: clamp(1.15rem, 4.8vw, 1.4rem) !important;
            line-height: 1.35 !important;
        }
        [data-testid="stMain"] [data-testid="stMarkdownContainer"] {
            overflow-wrap: anywhere;
            word-break: keep-all;
        }
        [data-testid="stMain"] [data-testid="stMetricValue"] {
            font-size: 1.35rem !important;
        }
        [data-testid="stMain"] [data-testid="stButton"] button,
        [data-testid="stMain"] [data-testid="stFormSubmitButton"] button,
        [data-testid="stMain"] [data-testid="stDownloadButton"] button {
            min-height: 44px;
            white-space: normal;
        }
        /* The two large entry choices are stacked vertically on phones. */
        .st-key-guest_start_banner_cards [data-testid="stHorizontalBlock"],
        .st-key-mobile_financial_form [data-testid="stHorizontalBlock"] {
            flex-direction: column !important;
            align-items: stretch !important;
        }
        .st-key-guest_start_banner_cards [data-testid="stHorizontalBlock"] > *,
        .st-key-mobile_financial_form [data-testid="stHorizontalBlock"] > * {
            width: 100% !important;
            max-width: 100% !important;
            min-width: 0 !important;
            flex: 1 1 100% !important;
        }
        [class*="st-key-financial_amount_desktop_"] { display: none !important; }
        [class*="st-key-financial_amount_mobile_"] { display: block !important; }
        .st-key-mobile_financial_metrics [data-testid="stMetricLabel"] p {
            font-size: 0.82rem !important;
        }
        /* A long report should not occupy most of a phone screen. */
        .st-key-mobile_report_editor textarea {
            height: min(52vh, 390px) !important;
            min-height: 230px !important;
        }
        .st-key-guest_start_banner_cards [data-testid="stButton"] button {
            min-height: 138px !important;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Consistent accessible cards, muted helper text and compact responsive controls.
global_style()

st.title("AI 기업진단 지원 서비스")
st.caption("재무·기업분석부터 현장실사, 검토보고서 초안까지")

mode, user_client = render_auth_choice()
st.session_state["access_mode"] = mode
if mode == "pending":
    # Do not show app navigation or database-connected pages before choosing
    # guest mode or completing verified Supabase login.
    st.stop()
if mode == "guest":
    st.info("비로그인 체험: 분석 자료는 현재 브라우저 세션에서만 유지되며 DB에 저장되지 않습니다.")
else:
    render_company_selector()

pages = [
    st.Page(
        "app_pages/upload.py",
        title="기업자료 업로드",
        icon="📁"
    ),
    *([st.Page(
        "app_pages/companies.py",
        title="저장된 기업 조회",
        icon="🔎"
    )] if mode == "signed_in" else []),
    st.Page(
        "app_pages/analysis.py",
        title="분석 결과",
        icon="📊"
    ),
    st.Page(
        "app_pages/inspection.py",
        title="현장실사",
        icon="📋"
    ),
    st.Page(
        "app_pages/report.py",
        title="보고서",
        icon="📄"
    )
]

# Optional, external anonymous survey. Never transmit session/enterprise data.
with st.sidebar:
    st.divider()
    st.markdown("#### 📝 사용자 만족도 조사")
    st.caption("이용 중 불편했거나 개선할 점이 있다면 알려주세요. (약 3분, 선택 참여)")
    st.link_button("설문 참여하기 ↗", "https://docs.google.com/forms/d/e/1FAIpQLSdG0NE7hLhXaCvCUYt9lK03_gVVpl8g2ePHFdHeF7WpxAtgcA/viewform", use_container_width=True)

page = st.navigation(pages)
# Community Cloud can retain old imported modules after a GitHub update.
# Progress is presentation-only: a failed renderer must never stop the app.
with st.container(key="workflow_sticky_shell", border=True):
    progress_heading = st.empty()
    with st.container(key="workflow_stage_links"):
        progress_links = []
        for _ in range(2):
            progress_columns = st.columns(2, gap="small")
            progress_links.extend(column.empty() for column in progress_columns)
    progress_detail = st.empty()
progress_slot = {"heading": progress_heading, "links": progress_links, "detail": progress_detail}
page_title = getattr(page, "title", "")

def _safe_workflow_progress():
    try:
        import importlib
        import ui_progress
        if getattr(ui_progress, "PROGRESS_UI_VERSION", None) != "2026-12-10-sticky-v9":
            ui_progress = importlib.reload(ui_progress)
        ui_progress.render_workflow_progress(st.session_state, page_title, target=progress_slot)
    except Exception:
        # Fall back to a plain current-page indicator, without blocking navigation.
        try:
            progress_heading.caption("현재 단계: " + page_title)
        except Exception:
            pass

_safe_workflow_progress()
page.run()
# Refresh the same slot after actions that do not explicitly rerun.
_safe_workflow_progress()
