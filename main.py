
import streamlit as st
from company_selector import render_company_selector

st.set_page_config(
    page_title="AI 기업진단 지원 서비스",
    page_icon="📊",
    layout="wide"
)

st.title("AI 기업진단 지원 서비스")
st.caption("기업자료 분석 및 현장실사 준비를 지원하는 서비스")

render_company_selector()

pages = [
    st.Page(
        "app_pages/upload.py",
        title="기업자료 업로드",
        icon="📁"
    ),
    st.Page(
        "app_pages/companies.py",
        title="저장된 기업 조회",
        icon="🔎"
    ),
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

page = st.navigation(pages)
page.run()
