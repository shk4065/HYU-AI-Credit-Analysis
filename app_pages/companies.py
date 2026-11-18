"""Browse previously saved companies without exposing internal UUIDs."""
import streamlit as st

from company_selector import load_company
from supabase_client import get_supabase_client

st.title("② 저장된 기업 조회")
st.caption("Supabase에 저장된 기업을 검색하고 기존 자료를 불러옵니다.")

try:
    response = (get_supabase_client().table("companies")
                .select("id,company_name,business_registration_number,industry,industry_code,industry_name,establishment_date,employee_count")
                .order("company_name").execute())
    companies = response.data or []
except Exception as exc:
    st.error(f"기업 목록을 조회하지 못했습니다: {type(exc).__name__}")
    st.stop()

query = st.text_input("기업명 검색", placeholder="조회할 기업명을 입력하세요").strip().casefold()
matched = [company for company in companies
           if query in (company.get("company_name") or "").casefold()]
st.caption(f"조회 가능한 기업 {len(companies):,}개 · 검색 결과 {len(matched):,}개")

if not matched:
    st.info("일치하는 기업이 없습니다.")
    st.stop()

by_id = {company["id"]: company for company in matched}
selected_id = st.session_state.get("company_id")
options = list(by_id)
choice = st.selectbox(
    "조회할 기업 선택",
    options,
    index=options.index(selected_id) if selected_id in by_id else 0,
    format_func=lambda company_id: by_id[company_id].get("company_name") or "이름 없음",
    key="browse_company_choice",
)
selected = by_id[choice]
duplicate_count = sum(
    (item.get("company_name") or "") == (selected.get("company_name") or "")
    for item in matched
)
if duplicate_count > 1:
    st.warning("같은 이름의 기업이 여러 건 있습니다. 아래 사업자등록번호와 기본정보를 확인해 주세요.")

st.subheader("기업 기본정보")
left, right = st.columns(2)
with left:
    st.write("**기업명**", selected.get("company_name") or "미입력")
    st.write("**업종**", selected.get("industry") or "미입력")
    st.write("**KSIC 산업분류**", (
        f'{selected.get("industry_code")} · {selected.get("industry_name") or ""}'
        if selected.get("industry_code") else "미선택"
    ))
with right:
    st.write("**사업자등록번호**", selected.get("business_registration_number") or "미입력")
    st.write("**설립일**", selected.get("establishment_date") or "미입력")
    count = selected.get("employee_count")
    st.write("**직원 수**", str(count) if count is not None else "미입력")

try:
    documents_response = (get_supabase_client().table("documents")
                          .select("file_name,document_type")
                          .eq("company_id", choice).execute())
    saved_documents = documents_response.data or []
except Exception as exc:
    saved_documents = []
    st.warning(f"문서 목록을 조회하지 못했습니다: {type(exc).__name__}")

st.subheader(f"저장된 문서 ({len(saved_documents)}개)")
if saved_documents:
    for doc in saved_documents:
        st.write(f'• {doc.get("file_name") or "이름 없음"} ({doc.get("document_type") or "미분류"})')
else:
    st.info("등록된 문서가 없습니다.")

if st.button("이 기업으로 작업하기", type="primary"):
    try:
        load_company(choice)
        st.success("기업정보와 기존 분석·실사 결과를 불러왔습니다. 왼쪽 메뉴에서 다음 작업을 선택하세요.")
        st.rerun()
    except Exception as exc:
        st.error(f"기업자료를 불러오지 못했습니다: {type(exc).__name__}")

if st.session_state.get("company_id") == choice:
    st.info("현재 선택된 작업 기업입니다. 왼쪽 메뉴에서 기업분석, 현장실사 또는 보고서로 이동할 수 있습니다.")
st.caption("기업 고유번호(UUID)는 내부 데이터 연결에만 사용하며 화면에 표시하지 않습니다.")
