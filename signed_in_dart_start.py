"""Start a saved signed-in company's analysis from official Open DART, without a PDF.

Only an explicit button can create a new company. Existing saved companies
are reloaded without modifying their records or previous analyses.
"""
from datetime import date
import streamlit as st

from analysis_modules.dart_api import DartError, search_corporations, _json
from analysis_modules.dart_company_profile import (
    normalized_corp_name, fetch_company_basics, merge_missing_company_fields,
    parse_company_overview,
)
from analysis_modules.dart_local_index import search_bundled, AS_OF as LOCAL_INDEX_AS_OF
from analysis_modules.dart_directory_async import directory_status
from supabase_client import get_supabase_client
from company_selector import load_company

SIGNED_DART_UI_VERSION = "2026-12-10-listed-alias-v1"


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
        st.session_state["signed_dart_start_query_checked"] = query.strip()
        st.session_state.pop("signed_dart_start_matches", None)
        local = search_bundled(query)
        if local:
            st.session_state["signed_dart_start_matches"] = local
            st.session_state["signed_dart_start_unverified"] = True
            st.session_state.pop("signed_dart_start_pending", None)
        else:
            st.session_state["signed_dart_start_unverified"] = False
            st.session_state["signed_dart_start_pending"] = query.strip()

    if st.session_state.get("signed_dart_start_pending") == query.strip() and query.strip():
        status, entries, reason = directory_status(api_key)
        if status == "ready":
            st.session_state["signed_dart_start_matches"] = search_corporations(entries, query)
            st.session_state.pop("signed_dart_start_pending", None)
            if not st.session_state["signed_dart_start_matches"]:
                st.warning("검색 결과가 없습니다. 회사명을 확인해 주세요.")
        elif status == "loading":
            st.info("비상장 회사목록 조회 중입니다. 다른 기능도 사용 가능합니다.")
            st.button("검색 결과 확인", key="signed_dart_poll")
        else:
            st.warning("DART 기업목록 조회 실패: " + reason)
            st.session_state.pop("signed_dart_start_pending", None)
    if st.session_state.get("signed_dart_start_query_checked") != query.strip():
        st.session_state.pop("signed_dart_start_matches", None)

    # Fallback when fetching the entire corpCode.xml directory times out.
    # A single corporate overview API request is lighter, but the supplied
    # corporation code must independently match the entered company name.
    with st.expander("DART 전체 기업 목록 연결이 안 될 때 · 고유번호로 조회"):
        st.caption("Open DART 고유번호(숫자 8자리)를 알고 있다면 전체 기업 목록 다운로드 없이 조회할 수 있습니다. "
                   "회사명과 공식 기업개황이 일치해야 다음 단계로 진행됩니다.")
        st.link_button("Open DART에서 고유번호 확인하기", "https://opendart.fss.or.kr/guide/detail.do?apiGrpCd=DS001&apiId=2019018")
        direct_code = st.text_input(
            "DART 기업 고유번호 (8자리)", max_chars=8,
            key="signed_dart_direct_code",
            placeholder="숫자 8자리",
        ).strip()
        if st.button("고유번호로 기업 확인", key="signed_dart_direct_lookup",
                     use_container_width=True):
            if not query.strip():
                st.warning("먼저 위의 기업명을 입력해 주세요.")
            elif len(direct_code) != 8 or not direct_code.isdigit():
                st.warning("DART 고유번호를 숫자 8자리로 입력해 주세요.")
            else:
                try:
                    data = _json("company.json", api_key, corp_code=direct_code)
                    official_name = str(data.get("corp_name") or "")
                    if normalized_corp_name(official_name) != normalized_corp_name(query):
                        st.error("입력한 기업명과 DART 고유번호의 공식 회사명이 다릅니다. 연결하지 않았습니다.")
                    else:
                        parse_company_overview(data, direct_code, official_name)
                        st.session_state["signed_dart_start_matches"] = [{
                            "corp_name": official_name,
                            "corp_code": direct_code,
                            "stock_code": str(data.get("stock_code") or ""),
                        }]
                        st.session_state["signed_dart_start_unverified"] = False
                        st.session_state["signed_dart_start_query_checked"] = query.strip()
                        st.success("DART 기업개황에서 정확한 기업명을 확인했습니다.")
                        st.rerun()
                except DartError as exc:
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
    if st.session_state.get("signed_dart_start_unverified"):
        st.caption(f"상장법인 검색 자료 기준 {LOCAL_INDEX_AS_OF} · 공식 DART 기업개황 확인 전")
    st.caption("선택한 기업의 기본정보는 공식 Open DART 자료로 확인합니다. "
               "기존 계정 자료는 동의 없이 덮어쓰지 않습니다.")

    if st.button(
        "이 기업으로 분석 시작 →", key="signed_dart_start_prepare",
        type="primary", use_container_width=True,
    ):
        try:
            # The local crosswalk is only for discovery. Confirm official
            # identity before *any* user DB write, even for existing companies.
            if st.session_state.get("signed_dart_start_unverified"):
                raw = _json("company.json", api_key, corp_code=selected["corp_code"])
                if normalized_corp_name(raw.get("corp_name")) != normalized_corp_name(selected["corp_name"]):
                    raise DartError("선택한 회사와 공식 기업개황의 회사명이 일치하지 않습니다.")
                parse_company_overview(raw, selected["corp_code"], selected["corp_name"],
                                       expected_stock_code=selected.get("stock_code"))
                st.session_state["signed_dart_start_unverified"] = False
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
