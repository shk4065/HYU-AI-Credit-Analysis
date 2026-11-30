
import streamlit as st
from company_selector import render_company_selector
from auth_ui import render_auth_choice
from auth_browser import render_recovery_overlay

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

st.title("AI 기업진단 지원 서비스")
st.caption("기업자료 분석 및 현장실사 준비를 지원하는 서비스")

mode, user_client = render_auth_choice()
st.session_state["access_mode"] = mode
if mode == "pending":
    st.info("로그인 또는 회원가입을 진행해 주세요.")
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
page.run()
