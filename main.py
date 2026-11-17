import streamlit as st
from auth_ui import get_current_user_client, render_login, render_logout

st.set_page_config(page_title="AI 기업진단 지원 서비스", page_icon="📊", layout="wide")
st.title("AI 기업진단 지원 서비스")
st.caption("기업자료 분석 및 현장실사 준비를 지원하는 서비스")

# The app must never render a business page without an authenticated user.
if not st.session_state.get("auth_access_token"):
    render_login()
    st.stop()

user_client = get_current_user_client()
if user_client is None:
    st.warning("인증 세션이 만료되었습니다. 다시 로그인해 주세요.")
    render_login()
    st.stop()

with st.sidebar:
    st.caption(f"로그인: {st.session_state.get('auth_email', '직원')}")
    render_logout()

pages = [
    st.Page("app_pages/upload.py", title="기업자료 업로드", icon="📁"),
    st.Page("app_pages/analysis.py", title="기업분석 결과", icon="📊"),
    st.Page("app_pages/inspection.py", title="현장실사 입력", icon="📋"),
    st.Page("app_pages/report.py", title="보고서 출력", icon="📄"),
]
page = st.navigation(pages)
page.run()
