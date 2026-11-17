import streamlit as st
from supabase_client import get_supabase_client, clear_supabase_client

st.set_page_config(page_title="AI 기업진단 지원 서비스", page_icon="📊", layout="wide")

st.title("AI 기업진단 지원 서비스")
st.caption("기업자료 분석 및 현장실사 준비를 지원하는 서비스")

if not st.session_state.get("staff_authenticated", False):
    st.subheader("직원 로그인")
    with st.form("staff_login"):
        email = st.text_input("이메일")
        password = st.text_input("비밀번호", type="password")
        submitted = st.form_submit_button("로그인")
    if submitted:
        try:
            client = get_supabase_client()
            result = client.auth.sign_in_with_password({"email": email.strip(), "password": password})
            if not result.user or not result.session:
                raise ValueError("인증 세션을 발급받지 못했습니다.")
            st.session_state["staff_authenticated"] = True
            st.session_state["staff_email"] = result.user.email
            st.rerun()
        except Exception:
            st.error("로그인에 실패했습니다. 이메일과 비밀번호 또는 Supabase 설정을 확인해 주세요.")
    st.stop()

try:
    client = get_supabase_client()
    user_response = client.auth.get_user()
    if not user_response.user:
        raise ValueError("로그인 세션이 만료되었습니다.")
except Exception:
    clear_supabase_client()
    st.warning("로그인 세션을 확인할 수 없습니다. 다시 로그인해 주세요.")
    st.rerun()

with st.sidebar:
    st.caption(f"로그인: {st.session_state.get('staff_email', '')}")
    if st.button("로그아웃"):
        try:
            client.auth.sign_out()
        finally:
            clear_supabase_client()
        st.rerun()

pages = [
    st.Page("app_pages/upload.py", title="기업자료 업로드", icon="📁"),
    st.Page("app_pages/analysis.py", title="기업분석 결과", icon="📊"),
    st.Page("app_pages/inspection.py", title="현장실사 입력", icon="📋"),
    st.Page("app_pages/report.py", title="보고서 출력", icon="📄"),
]
page = st.navigation(pages)
page.run()
