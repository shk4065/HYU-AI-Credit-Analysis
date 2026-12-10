"""Isolated real Streamlit runtime for geometry tests; no API or secrets."""
import ast
from pathlib import Path
import streamlit as st
from ui_design import global_style

st.set_page_config(layout="wide")
source = Path("main.py").read_text(encoding="utf-8")
tree = ast.parse(source)
style = next(n.value.args[0].value for n in tree.body
             if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)
             and n.value.args and isinstance(n.value.args[0], ast.Constant)
             and isinstance(n.value.args[0].value, str)
             and "workflow_sticky_shell" in n.value.args[0].value)
st.markdown(style, unsafe_allow_html=True)
global_style()
st.title("AI 기업진단 UI 테스트")
pages = [
    st.Page("app_pages/upload.py", title="기업자료 업로드"),
    st.Page("app_pages/analysis.py", title="분석 결과"),
    st.Page("app_pages/inspection.py", title="현장실사"),
    st.Page("app_pages/report.py", title="보고서"),
]
def select_company():
    st.session_state["company_id"] = "test-company"
    st.session_state["company_data"] = {"company_id": "test-company", "company_info": {"company_name": "삼성전자"}}
    st.session_state["dart_verified_corp_test-company"] = {"corp_code": "12345678"}
st.button("테스트 기업 선택", on_click=select_company)

def apply_test_draft():
    st.session_state["dart_applied_test-company"] = {"draft_fingerprint": "fixture"}

st.button("테스트 금액 반영", on_click=apply_test_draft)
# Run exactly the production banner construction and refresh code, without
# running production page bodies or performing DART, AI or DB calls.
tail = source[source.index("page = st.navigation(pages)"):]
tail = tail.replace("page.run()", 'st.markdown("## 테스트 본문")\nfor i in range(30):\n    st.write("본문 내용", i)')
exec(compile(tail, "<production-banner>", "exec"))
