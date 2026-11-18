"""AI 기업진단: 로그인한 개인 공간과 비로그인 일회성 체험."""
import streamlit as st

from supabase_client import get_current_user_id, login, logout, signup

st.set_page_config(page_title="AI 기업진단 지원 서비스", page_icon="📊", layout="wide")
st.title("AI 기업진단 지원 서비스")
st.caption("대학 팀 프로젝트용 시제품입니다. 신용보증기금의 공식 서비스가 아닙니다.")
st.warning("실제 기업의 비공개 자료, 개인정보, 금융정보를 업로드하지 말고 공개자료 또는 가상 자료로 체험해 주세요.")

if get_current_user_id():
    with st.sidebar:
        st.success("로그인된 개인 공간")
        if st.button("로그아웃"):
            logout()
            st.rerun()
    from company_selector import render_company_selector
    render_company_selector()

    pages = [
        st.Page("app_pages/upload.py", title="기업자료 업로드", icon="📁"),
        st.Page("app_pages/companies.py", title="내 기업 조회", icon="🔎"),
        st.Page("app_pages/analysis.py", title="기업분석 결과", icon="📊"),
        st.Page("app_pages/inspection.py", title="현장실사 입력", icon="📋"),
        st.Page("app_pages/report.py", title="보고서 출력", icon="📄"),
    ]
    st.navigation(pages).run()
else:
    mode = st.radio("이용 방법 선택", ["비로그인 체험", "로그인 / 회원가입"], horizontal=True)
    if mode == "비로그인 체험":
        st.info("체험 내용은 Supabase에 저장되지 않으며, 이 브라우저의 현재 세션에서만 유지됩니다.")
        st.navigation([st.Page("app_pages/demo.py", title="일회성 AI 기업분석 체험", icon="🧪")]).run()
    else:
        st.subheader("로그인하면 본인 기업자료만 저장하고 다시 조회할 수 있습니다.")
        signin_tab, signup_tab = st.tabs(["로그인", "회원가입"])
        with signin_tab:
            with st.form("signin_form"):
                email = st.text_input("이메일", key="login_email")
                password = st.text_input("비밀번호", type="password", key="login_password")
                submitted = st.form_submit_button("로그인", type="primary")
            if submitted:
                try:
                    login(email.strip(), password)
                    st.rerun()
                except Exception:
                    st.error("로그인에 실패했습니다. 이메일, 비밀번호 및 이메일 인증 상태를 확인해 주세요.")
        with signup_tab:
            with st.form("signup_form"):
                new_email = st.text_input("가입 이메일", key="signup_email")
                new_password = st.text_input("가입 비밀번호 (8자 이상)", type="password", key="signup_password")
                submitted_signup = st.form_submit_button("회원가입")
            if submitted_signup:
                if len(new_password) < 8:
                    st.warning("비밀번호는 8자 이상으로 설정해 주세요.")
                else:
                    try:
                        signup(new_email.strip(), new_password)
                        st.success("가입 요청이 접수되었습니다. 이메일 인증이 활성화되어 있다면 메일 인증 후 로그인해 주세요.")
                    except Exception:
                        st.error("가입에 실패했습니다. 이메일 형식 또는 인증 설정을 확인해 주세요.")
