"""Shared company selection and per-company session restoration."""
import streamlit as st
from supabase_client import get_supabase_client

RESULT_TABLES = {
    "financial_analyses": ("financial_analysis_result", "analysis_data"),
    "company_analyses": ("company_analysis_result", "analysis_data"),
    "inspection_results": ("inspection_results", "inspection_data"),
}
RESET_KEYS = ("company_id", "company_data", "financial_data", "financial_analysis_result",
              "company_analysis_result", "inspection_results")


def load_company(company_id):
    db = get_supabase_client()
    record_response = (db.table("companies")
                       .select("id,company_name,business_registration_number,industry,industry_code,industry_name,establishment_date,employee_count")
                       .eq("id", company_id).limit(1).execute())
    if not record_response.data:
        raise ValueError("선택한 기업이 존재하지 않습니다.")
    record = record_response.data[0]
    document_response = (db.table("documents")
                         .select("file_name,document_type,extracted_text")
                         .eq("company_id", company_id).execute())
    documents = [
        {"file_name": d.get("file_name"), "document_type": d.get("document_type"),
         "text": d.get("extracted_text") or ""}
        for d in (document_response.data or [])
    ]
    results = {}
    for table, (key, column) in RESULT_TABLES.items():
        response = (db.table(table).select(column).eq("company_id", company_id)
                    .order("created_at", desc=True).limit(1).execute())
        results[key] = (response.data[0].get(column) or {}) if response.data else {}

    # Financial editor drafts must not carry across selected companies.
    for key in list(st.session_state):
        if key.startswith("b_fin_"):
            st.session_state.pop(key, None)
    # Apply state only after all reads succeed, preventing partial switches.
    for key in RESET_KEYS:
        st.session_state.pop(key, None)
    st.session_state["company_id"] = company_id
    st.session_state["company_data"] = {
        "company_id": company_id,
        "company_info": {
            "company_name": record.get("company_name") or "",
            "business_registration_number": record.get("business_registration_number"),
            "industry": record.get("industry") or "",
            "industry_code": record.get("industry_code"),
            "industry_name": record.get("industry_name"),
            "establishment_date": record.get("establishment_date") or "",
            "employee_count": record.get("employee_count"),
        },
        "documents": documents,
    }
    st.session_state["financial_data"] = {
        "company_id": company_id, "company_name": record.get("company_name") or "",
        "currency": "KRW", "unit": "원", "financials": [],
    }
    st.session_state.update(results)


def render_company_selector():
    with st.sidebar:
        st.subheader("작업 기업 선택")
        try:
            response = (get_supabase_client().table("companies")
                        .select("id,company_name,business_registration_number")
                        .order("company_name").execute())
            companies = response.data or []
        except Exception as exc:
            st.error(f"기업 목록 조회 실패: {type(exc).__name__}")
            return

        by_id = {c["id"]: c for c in companies}
        ids = [""] + list(by_id)
        current = st.session_state.get("company_id") or ""
        if current not in by_id:
            current = ""
        choice = st.selectbox(
            "저장된 기업",
            ids,
            index=ids.index(current),
            format_func=lambda cid: (
                by_id[cid].get("company_name") or "이름 없음"
            ) if cid else "기업을 선택하세요",
        )
        if choice and (choice != st.session_state.get("company_id")
                       or st.session_state.get("company_data", {}).get("company_id") != choice):
            try:
                load_company(choice)
                st.rerun()
            except Exception as exc:
                st.error(f"기업자료 불러오기 실패: {type(exc).__name__}")
        elif not choice and st.session_state.get("company_id"):
            for key in list(st.session_state):
                if key.startswith("b_fin_"):
                    st.session_state.pop(key, None)
            for key in RESET_KEYS:
                st.session_state.pop(key, None)
            st.rerun()
