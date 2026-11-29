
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
        title="기업분석 결과",
        icon="📊"
    ),
    st.Page(
        "app_pages/inspection.py",
        title="현장실사 입력",
        icon="📋"
    ),
    st.Page(
        "app_pages/report.py",
        title="보고서 출력",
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
