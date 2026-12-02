"""Start a saved signed-in company's analysis from official Open DART, without a PDF.

Only an explicit button can create a new company. Existing saved companies
are reloaded without modifying their records or previous analyses.
"""
from datetime import date
import streamlit as st

from analysis_modules.dart_api import DartError, search_corporations
from analysis_modules.dart_company_profile import (
    normalized_corp_name, fetch_company_basics, merge_missing_company_fields,
)
from dart_entry_ui import _directory
from supabase_client import get_supabase_client
from company_selector import load_company


def render_signed_in_dart_start():
    st.subheader("DART 공시 기업 검색")
    st.caption("공식 공시 기업을 선택하면 PDF 없이 재무·기업분석을 시작할 수 있습니다. "
               "이미 저장한 기업은 기존 자료와 분석 결과를 유지합니다.")
    api_key = str(st.secrets.get("DART_API_KEY", "") or "").strip()
    if not api_key:
        st.warning("DART API 인증키가 설정되지 않았습니다. PDF 업로드 방식은 계속 사용할 수 있습니다.")
        return

    query = st.text_input(
        "검색할 공시 기업명", placeholder="예: 삼성전자, 현대자동차",
        key="signed_dart_start_query",
    )
    if st.button("DART 기업 찾기", key="signed_dart_start_search", use_container_width=True):
        try:
            matches = search_corporations(_directory(api_key), query)
            st.session_state["signed_dart_start_matches"] = matches
            if not matches:
                st.warning("검색 결과가 없습니다. 회사명을 확인해 주세요.")
        except DartError as exc:
            st.session_state.pop("signed_dart_start_matches", None)
            st.warning(str(exc))

    matches = st.session_state.get("signed_dart_start_matches") or []
    if not matches:
        return
    labels = [
        f"{item['corp_name']} · {item['corp_code']} ({item.get('stock_code') or '비상장'})"
        for item in matches
    ]
    label = st.selectbox("공시 법인을 정확히 선택하세요", labels, key="signed_dart_start_choice")
    selected = matches[labels.index(label)]
    st.caption("선택한 기업의 기본정보는 공식 Open DART 자료로 확인합니다. "
               "기존 계정 자료는 동의 없이 덮어쓰지 않습니다.")

    if st.button(
        "이 기업으로 분석 시작 →", key="signed_dart_start_prepare",
        type="primary", use_container_width=True,
    ):
        try:
            db = get_supabase_client()
            user = db.auth.get_user().user
            if not user:
                st.error("로그인 인증을 확인하지 못했습니다. 다시 로그인해 주세요.")
                return
            # Retrieve only the currently authenticated user's visible companies.
            response = (db.table("companies")
                        .select("id,company_name")
                        .eq("user_id", str(user.id))
                        .execute())
            candidates = [
                row for row in (response.data or [])
                if normalized_corp_name(row.get("company_name"))
                == normalized_corp_name(selected["corp_name"])
            ]
            if len(candidates) > 1:
                st.error("동일한 이름의 저장된 기업이 여러 건입니다. 저장된 기업 조회에서 직접 선택해 주세요.")
                return

            existing_id = candidates[0]["id"] if candidates else None
            if not existing_id:
                # Read-only API fetch happens before a new company is created.
                profile = fetch_company_basics(
                    api_key, selected["corp_code"], selected["corp_name"],
                    date.today().year - 1,
                )
                if not profile.get("basic_source"):
                    st.warning("공식 기업개황을 확인하지 못했습니다. 신규 기업을 자동 등록하지 않았습니다.")
                    return
                basics = merge_missing_company_fields({}, profile)
                payload = {
                    "user_id": str(user.id),
                    "company_name": selected["corp_name"],
                    "industry": basics.get("industry") or None,
                    "industry_code": basics.get("industry_code") or None,
                    "industry_name": basics.get("industry_name") or None,
                    "establishment_date": basics.get("establishment_date") or None,
                    "employee_count": (
                        int(basics["employee_count"])
                        if str(basics.get("employee_count") or "").isdigit() else None
                    ),
                }
                inserted = db.table("companies").insert(payload).select("id").execute()
                if not inserted.data:
                    st.error("새 기업의 기본정보를 저장하지 못했습니다.")
                    return
                existing_id = inserted.data[0]["id"]
            else:
                st.info("이미 저장된 기업을 찾았습니다. 기존 기업자료와 분석 결과를 유지하여 불러옵니다.")

            # Restore all existing financial/company/inspection results for the
            # selected company; never carry a different company's results.
            load_company(existing_id)
            scope = str(existing_id)
            st.session_state[f"dart_verified_corp_{scope}"] = {
                "corp_name": selected["corp_name"],
                "corp_code": selected["corp_code"],
            }
            st.session_state[f"dart_matches_{scope}"] = [selected]
            st.session_state[f"dart_search_{scope}"] = selected["corp_name"]
            st.session_state["signed_dart_just_selected"] = scope
            st.switch_page("app_pages/analysis.py")
        except (DartError, ValueError) as exc:
            st.warning(str(exc))
        except Exception as exc:
            st.error(f"DART 기업 연결 실패 ({type(exc).__name__}). 저장 및 접근 권한을 확인해 주세요.")
