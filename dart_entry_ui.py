"""Optional Open DART source selector for the existing B review form.

No DB writes and no automatic acceptance of figures. Available after a
company has been selected or prepared through the existing upload flow.
"""
import re
from datetime import date

import streamlit as st
from analysis_modules.dart_api import DartError, corporation_codes, search_corporations, fetch_annual_draft
from analysis_modules.dart_directory_async import directory_status
from analysis_modules.dart_local_index import search_bundled, AS_OF as LOCAL_INDEX_AS_OF
from analysis_modules.financial_integration import METRIC_FIELDS
from analysis_modules.amount_display import compact_amount, exact_amount
from ui_responsive import render_financial_amounts
from analysis_modules.dart_review import fingerprint, is_dart_review_complete


def _name(s):
    from analysis_modules.dart_company_profile import normalized_corp_name
    return normalized_corp_name(s)


@st.cache_data(ttl=86400, show_spinner=False)
def _directory(api_key):
    return corporation_codes(api_key)


def render_dart_import(scope, company_name, reload_fields):
    with st.expander("DART 재무정보 조회", expanded=True):
        st.caption("공시에서 전기·당기 금액을 가져옵니다. 확인하기 전에는 분석값을 바꾸지 않습니다.")
        try:
            api_key = str(st.secrets.get("DART_API_KEY", "") or "").strip()
        except Exception:
            api_key = ""
        if not api_key:
            st.info("현재 DART API 인증키가 설정되지 않았습니다. "
                    "관리자가 Streamlit Secrets에 DART_API_KEY를 등록하면 사용할 수 있습니다. "
                    "기존 PDF 업로드와 재무분석은 그대로 이용 가능합니다.")
            st.link_button("Open DART 인증키 발급", "https://opendart.fss.or.kr/")
            return

        # A guest can start with an unverified candidate during a DART outage.
        # Recheck its identity directly (without downloading the entire ZIP).
        pending = st.session_state.get(f"dart_pending_corp_{scope}") or {}
        if pending and _name(pending.get("corp_name")) == _name(company_name):
            st.warning(
                "DART 기업개황 연결이 실패해 이 기업의 공식 정보가 아직 확인되지 않았습니다. "
                "공식 재무금액을 가져오기 전에 아래에서 다시 확인해 주세요."
            )
            if st.button("DART 기업정보 다시 확인", key=f"dart_pending_retry_{scope}"):
                try:
                    # Verify any dated-index company, not just the three
                    # hardcoded popular examples. Official name + code required.
                    from analysis_modules.dart_api import _json
                    from analysis_modules.dart_company_profile import (
                        normalized_corp_name, parse_company_overview,
                    )
                    raw = _json("company.json", api_key, corp_code=pending["corp_code"])
                    official_name = str(raw.get("corp_name") or "").strip()
                    selected = {
                        "corp_name": official_name,
                        "corp_code": pending["corp_code"],
                        "stock_code": str(raw.get("stock_code") or ""),
                    }
                    profile = parse_company_overview(raw, pending["corp_code"], pending["corp_name"],
                                                     expected_stock_code=pending.get("stock_code"))
                    st.session_state[f"dart_matches_{scope}"] = [selected]
                    from analysis_modules.dart_company_profile import verified_company_identity
                    st.session_state[f"dart_verified_corp_{scope}"] = verified_company_identity(selected, profile)
                    st.session_state.pop(f"dart_pending_corp_{scope}", None)
                    data = st.session_state.get("company_data") or {}
                    if str(data.get("company_id")) == str(scope):
                        from analysis_modules.dart_company_profile import merge_missing_company_fields
                        data["company_info"] = merge_missing_company_fields(
                            data.get("company_info") or {}, profile
                        )
                        st.session_state["company_data"] = data
                    st.success("기업개황 공식 확인 완료")
                    st.rerun()
                except DartError as error:
                    st.warning(str(error))
            st.info(
                "공식 조회가 불가능해도 재무분석은 중단되지 않습니다. "
                "아래 '재무비율 계산 및 금액 확인'에서 공시 원문을 확인한 금액을 "
                "직접 입력할 수 있으며 PDF 파일은 필수가 아닙니다."
            )
            st.caption(
                "직접 입력한 재무 수치는 공식 DART 자동 조회값이 아닙니다. "
                "회계연도·연결/별도 기준과 원본 출처를 확인한 후 계산하세요."
            )
            return

        search_key = f"dart_search_{scope}"
        query = st.text_input("DART 기업 검색", value=str(company_name or ""),
                              key=search_key, help="공시대상 기업명으로 검색합니다.")
        if st.button("공시 기업 검색", key=f"dart_lookup_{scope}"):
            st.session_state.pop(f"dart_matches_{scope}", None)
            local = search_bundled(query)
            if local:
                st.session_state[f"dart_matches_{scope}"] = local
                st.session_state.pop(f"dart_lookup_pending_{scope}", None)
                st.session_state[f"dart_local_unverified_{scope}"] = True
            else:
                st.session_state[f"dart_lookup_pending_{scope}"] = _name(query)
                st.session_state.pop(f"dart_local_unverified_{scope}", None)
        if st.session_state.get(f"dart_lookup_pending_{scope}") == _name(query) and len(_name(query)) >= 2:
            state, rows, note = directory_status(api_key)
            if state == "ready":
                options = search_corporations(rows, query)
                st.session_state[f"dart_matches_{scope}"] = options
                st.session_state.pop(f"dart_lookup_pending_{scope}", None)
                if not options:
                    st.info("일치하는 공시 기업이 없습니다. 다른 회사명으로 검색하거나 문서를 업로드하세요.")
                elif "이전에 확인한" in note:
                    st.caption(note)
            elif state == "loading":
                st.info("DART 기업목록 확인 중입니다. 다른 화면도 사용할 수 있으며, 잠시 뒤 '검색 결과 확인'을 눌러 주세요.")
                st.button("검색 결과 확인", key=f"dart_directory_poll_{scope}")
            else:
                st.session_state.pop(f"dart_lookup_pending_{scope}", None)
                st.warning("DART 기업목록 조회 실패: " + note)
                st.caption("다시 검색하거나 직접 자료 업로드를 이용할 수 있습니다.")
        matches = st.session_state.get(f"dart_matches_{scope}", [])
        if matches and st.session_state.get(f"dart_local_unverified_{scope}"):
            st.caption(f"회사 검색 목록: {LOCAL_INDEX_AS_OF} 기준 공개 자료 · 실시간 DART 기업개황 확인 전")
        if not matches:
            return
        choices = [f"{r['corp_name']} · {r['corp_code']} ({r['stock_code'] or '비상장'})" for r in matches]
        label = st.selectbox("검색 결과에서 분석할 법인을 정확히 선택하세요", choices,
                             key=f"dart_match_{scope}")
        selected = matches[choices.index(label)]
        from analysis_modules.dart_company_profile import verified_company_name_matches, verified_company_identity
        current_identity = st.session_state.get(f"dart_verified_corp_{scope}") or {}
        same_verified = (current_identity.get("corp_code") == selected["corp_code"]
                         and verified_company_name_matches(current_identity, company_name)
                         and verified_company_name_matches(current_identity, selected["corp_name"]))
        if _name(selected["corp_name"]) != _name(company_name) and not same_verified:
            st.session_state.pop(f"dart_verified_corp_{scope}", None)
            st.warning("현재 선택된 기업명과 DART 법인명이 다릅니다. 다른 기업 재무정보가 섞이지 않도록 불러오기를 차단했습니다.")
            return
        # A verified same-company code is the only identity accepted for C's
        # DART original document download. Never infer from a similar name.
        if st.session_state.get(f"dart_local_unverified_{scope}"):
            st.warning("내장 목록의 기업번호는 현재 공식 검증 전입니다. 기업개황을 조회해 확인한 뒤 재무자료 조회가 가능합니다.")
            if st.button("DART 기업개황 공식 확인", key=f"dart_local_verify_{scope}"):
                from analysis_modules.dart_api import _json
                from analysis_modules.dart_company_profile import normalized_corp_name, parse_company_overview
                try:
                    response = _json("company.json", api_key, corp_code=selected["corp_code"])
                    profile = parse_company_overview(response, selected["corp_code"], selected["corp_name"],
                                           expected_stock_code=selected.get("stock_code"))
                    st.session_state[f"dart_verified_corp_{scope}"] = verified_company_identity(selected, profile)
                    st.session_state[f"dart_local_unverified_{scope}"] = False
                    st.rerun()
                except DartError as error:
                    st.warning("공식 신원 확인 실패: " + str(error))
            return
        if not same_verified:
            st.session_state[f"dart_verified_corp_{scope}"] = verified_company_identity(selected)
        year = st.selectbox("사업보고서 회계연도", list(range(date.today().year - 1, 2014, -1)),
                            key=f"dart_year_{scope}")
        # Change the radio only before it is created on the next rerun.
        basis_key = f"dart_basis_{scope}"
        switch_key = f"dart_basis_switch_{scope}"
        notice_key = f"dart_basis_notice_{scope}"
        selection = (selected["corp_code"], year)
        pending_switch = st.session_state.pop(switch_key, None)
        if pending_switch == selection:
            st.session_state[basis_key] = "별도(OFS)"
        basis = st.radio("재무제표 기준", ["연결(CFS)", "별도(OFS)"], horizontal=True,
                         key=basis_key)
        fs_div = "CFS" if basis.startswith("연결") else "OFS"
        if st.button("DART 재무정보 조회", key=f"dart_fetch_{scope}"):
            st.session_state.pop(notice_key, None)
            try:
                from analysis_modules.dart_financial_basis import fetch_with_basis_fallback
                with st.spinner("공식 DART 재무정보 확인 중..."):
                    draft, actual_basis = fetch_with_basis_fallback(api_key, selected["corp_code"], year, fs_div)
                st.session_state[f"dart_draft_{scope}"] = {
                    "draft": draft, "corp_code": selected["corp_code"], "year": year, "basis": actual_basis
                }
                if actual_basis != fs_div:
                    st.session_state[switch_key] = selection
                    st.session_state[notice_key] = selection
                    st.rerun()
            except DartError as error:
                st.session_state.pop(f"dart_draft_{scope}", None)
                st.warning(str(error))
        current = st.session_state.get(f"dart_draft_{scope}", {})
        if (current.get("corp_code") != selected["corp_code"] or
                current.get("year") != year or current.get("basis") != fs_div):
            return
        if fs_div == "OFS" and st.session_state.get(notice_key) == selection:
            st.info("해당 연도의 연결재무제표 조회 자료가 없어 별도(OFS) 재무제표를 조회했습니다. 별도 기준임을 확인한 뒤 금액을 반영해 주세요.")
        draft = current.get("draft", {})
        applied = st.session_state.get(f"dart_applied_{scope}") or {}
        applied_current = applied.get("draft_fingerprint") == fingerprint(draft)
        if applied_current:
            st.success("✅ 조회 금액이 재무비율 계산 입력칸에 반영되었습니다. 아래 '재무비율 계산 및 금액 확인' 영역에서 입력값을 확인하고 계산하세요.")
        st.success(f"DART 조회 완료 · {year}년 사업보고서 · {draft.get('basis')}재무제표")
        # Explicit reviewer confirmation is tracked separately from API retrieval.
        b_result = st.session_state.get("financial_analysis_result") or {}
        confirmation = st.session_state.get(f"dart_confirmed_{scope}")
        current_confirmed = is_dart_review_complete(confirmation, draft, b_result, scope)
        if current_confirmed:
            st.info("DART 조회 금액과 계산 입력값 일치 · 재무비율 계산 완료 (공시 원본 검증과는 별개)")
        elif (isinstance(b_result, dict) and b_result.get("status") == "success"
              and str(b_result.get("company_scope")) == scope):
            st.caption("이전 재무분석 결과가 있습니다. 현재 조회값과 일치하는지 확인해 주세요.")
        else:
            st.caption("재무비율 계산 대기")
        st.caption(
            "금액은 읽기 쉬운 단위로 표시됩니다. 실제 계산에는 원본 금액을 사용합니다."
        )
        summary_rows = [
            {"항목": name,
             f"전기 {draft['previous_year']}년": compact_amount(
                 draft["values"].get(field, {}).get("previous"), "원"),
             f"당기 {draft['current_year']}년": compact_amount(
                 draft["values"].get(field, {}).get("current"), "원"),
             "근거 계정명": draft.get("sources", {}).get(field, {}).get("page", "")}
            for field, name in METRIC_FIELDS
        ]
        render_financial_amounts(
            summary_rows, name=f"dart_summary_{scope}",
            previous_key=f"전기 {draft['previous_year']}년",
            current_key=f"당기 {draft['current_year']}년",
            details=("근거 계정명",),
        )
        if st.checkbox("정확한 원 단위 금액 보기 (원본 대조·복사용)",
                       key=f"dart_show_exact_{scope}"):
            exact_rows = [
                {"항목": name,
                 f"전기 {draft['previous_year']}년 · 원": exact_amount(
                     draft["values"].get(field, {}).get("previous"), "원"),
                 f"당기 {draft['current_year']}년 · 원": exact_amount(
                     draft["values"].get(field, {}).get("current"), "원")}
                for field, name in METRIC_FIELDS
            ]
            render_financial_amounts(
                exact_rows, name=f"dart_exact_{scope}",
                previous_key=f"전기 {draft['previous_year']}년 · 원",
                current_key=f"당기 {draft['current_year']}년 · 원",
            )
            st.caption("표시만 쉼표로 구분했습니다. 원본 수치와 단위를 변경하거나 반올림하지 않았습니다.")
        for warning in draft.get("warnings", []):
            st.warning(warning)
        st.caption(
            "원본 공시와 금액·연도를 확인해 주세요. 비어 있는 금액은 0원으로 처리하지 않습니다."
        )
        if applied_current:
            st.info("금액 반영 완료 · 아래 계산 입력칸이 열려 있습니다. 아직 재무비율을 계산한 것은 아닙니다.")
        if st.button(
            "조회한 금액을 입력칸에 다시 반영" if applied_current else "조회한 금액을 입력칸에 반영 →",
            key=f"dart_apply_{scope}", type="primary", use_container_width=True,
        ):
            st.session_state[f"dart_applied_{scope}"] = {
                "draft": draft, "draft_fingerprint": fingerprint(draft)
            }
            st.session_state.pop(f"dart_confirmed_{scope}", None)
            reload_fields(scope, draft)
            st.session_state[f"dart_apply_just_completed_{scope}"] = True
            st.rerun()


# Official DART corporation identifiers confirmed for prominent public-company
# examples. These are hints, never proof: company.json must verify each name.
# This avoids a 25-second-per-attempt full corporation-list ZIP on cold phones.
_GUEST_DIRECT_CORPS = {
    "삼성전자": "00126380",
    "SK하이닉스": "00164779",
    "현대자동차": "00164742",
}


def _guest_direct_match(query, api_key):
    """Return a verified corporation and its official overview, or None."""
    from analysis_modules.dart_api import _json
    from analysis_modules.dart_company_profile import normalized_corp_name, parse_company_overview

    name_key = normalized_corp_name(query)
    code = next(
        (corp_code for corp_name, corp_code in _GUEST_DIRECT_CORPS.items()
         if normalized_corp_name(corp_name) == name_key),
        None,
    )
    if not code:
        return None
    raw = _json("company.json", api_key, corp_code=code)
    official_name = str(raw.get("corp_name") or "").strip()
    profile = parse_company_overview(raw, code, query)
    return ({"corp_name": official_name, "corp_code": code,
             "stock_code": str(raw.get("stock_code") or "")}, profile)


def _prepare_guest_company(selected, company_profile=None, *, verified=True):
    """Create isolated guest session and navigate; never write to Supabase."""
    from uuid import uuid4
    from analysis_modules.dart_company_profile import merge_missing_company_fields, verified_company_identity

    new_scope = "guest-" + str(uuid4())
    for session_key in ("financial_analysis_result", "company_analysis_result",
                        "inspection_results", "report_draft", "company_analysis",
                        "inspection_data"):
        st.session_state.pop(session_key, None)
    st.session_state["company_id"] = new_scope
    base_info = {
        "company_name": selected["corp_name"], "business_registration_number": None,
        "industry": "", "industry_code": None, "industry_name": None,
        "establishment_date": "", "employee_count": "",
    }
    info = merge_missing_company_fields(base_info, company_profile or {})
    st.session_state["company_data"] = {
        "company_id": new_scope, "company_info": info,
        "documents": [], "financial_analysis": None,
    }
    st.session_state[f"dart_basics_fetched_{new_scope}"] = bool(company_profile)
    st.session_state["financial_data"] = {
        "company_id": new_scope, "company_name": selected["corp_name"],
        "currency": "KRW", "unit": "원", "financials": [],
    }
    if verified:
        st.session_state[f"dart_matches_{new_scope}"] = [selected]
        st.session_state[f"dart_verified_corp_{new_scope}"] = verified_company_identity(selected, company_profile)
    elif re.fullmatch(r"\d{8}", str(selected.get("corp_code") or "")):
        # Candidate code is NOT a verified DART identity.
        st.session_state[f"dart_pending_corp_{new_scope}"] = {
            "corp_name": selected["corp_name"], "corp_code": selected["corp_code"],
            "stock_code": selected.get("stock_code", "")
        }
    st.session_state[f"dart_search_{new_scope}"] = selected["corp_name"]
    st.session_state[f"dart_overview_retrieved_at_{new_scope}"] = (
        date.today().isoformat() if company_profile else ""
    )
    st.session_state["guest_dart_just_selected"] = new_scope
    st.switch_page("app_pages/analysis.py")


GUEST_DART_UI_VERSION = "2026-12-10-basis-fallback-v4"


def render_guest_dart_start():
    """Search DART and begin an isolated, PDF-free guest analysis."""
    from analysis_modules.dart_api import _json
    from analysis_modules.dart_company_profile import parse_company_overview

    with st.expander("🏦 DART 기업 바로 체험", expanded=True):
        st.caption(
            "기업을 검색하면 공식 DART 법인을 확인하고 재무·기업분석으로 이동합니다. "
            "삼성전자·현대자동차·SK하이닉스처럼 정확히 일치하는 회사는 "
            "기업개황 확인 후 바로 시작합니다."
        )
        try:
            api_key = str(st.secrets.get("DART_API_KEY", "") or "").strip()
        except Exception:
            api_key = ""
        if not api_key:
            st.info("현재 DART API가 준비되지 않았습니다. 파일 업로드 방식은 이용할 수 있습니다.")
            return

        query = st.text_input(
            "체험할 공시 기업명", placeholder="예: 삼성전자, 현대자동차",
            key="guest_dart_company_query",
        )
        normalized_query = _name(query)
        if st.button("DART 기업 찾기", key="guest_dart_search_button"):
            for state in (
                "guest_dart_matches", "guest_dart_search_query",
                "guest_dart_pending_direct", "guest_dart_search_failure",
                "guest_dart_lookup_pending", "guest_dart_local_unverified",
                "guest_dart_selection_failed",
            ):
                st.session_state.pop(state, None)
            if len(normalized_query) < 2:
                st.warning("검색할 기업명을 두 글자 이상 입력해 주세요.")
                return
            # Dated local DART-derived list resolves commonly searched
            # listed companies without any external request. Code remains
            # pending until the official company.json response matches.
            local = search_bundled(query)
            if local:
                st.session_state["guest_dart_matches"] = local
                st.session_state["guest_dart_search_query"] = normalized_query
                st.session_state["guest_dart_local_unverified"] = True
                st.session_state.pop("guest_dart_lookup_pending", None)
            else:
                st.session_state.pop("guest_dart_local_unverified", None)
            direct_code = next(
                (v for k, v in _GUEST_DIRECT_CORPS.items()
                 if _name(k) == normalized_query), None
            ) if not local else None
            if local:
                pass
            elif direct_code:
                try:
                    with st.spinner("공식 기업개황 확인 중입니다. 응답이 늦으면 다른 방법을 안내합니다..."):
                        verified = _guest_direct_match(query, api_key)
                    if verified:
                        selected, profile = verified
                        _prepare_guest_company(selected, profile)
                        return
                except DartError as exc:
                    st.session_state["guest_dart_pending_direct"] = {
                        "corp_name": next(k for k, v in _GUEST_DIRECT_CORPS.items() if v == direct_code),
                        "corp_code": direct_code,
                        "query": normalized_query,
                    }
                    st.session_state["guest_dart_search_failure"] = {
                        "query": normalized_query, "message": str(exc),
                    }
            else:
                # Never block the phone waiting for the entire DART ZIP.
                st.session_state["guest_dart_lookup_pending"] = normalized_query

        if st.session_state.get("guest_dart_lookup_pending") == normalized_query and normalized_query:
            state, rows, note = directory_status(api_key)
            if state == "ready":
                matches = search_corporations(rows, query)
                st.session_state["guest_dart_matches"] = matches
                st.session_state["guest_dart_search_query"] = normalized_query
                st.session_state.pop("guest_dart_lookup_pending", None)
                if not matches:
                    st.info("일치하는 공시 기업이 없습니다. 회사명 표기를 확인해 주세요.")
                elif "이전에 확인한" in note:
                    st.caption(note)
            elif state == "loading":
                st.info(
                    "기업목록은 백그라운드에서 조회 중입니다. 이 화면에서 다른 기능을 "
                    "이용할 수 있습니다. 잠시 뒤 '검색 결과 확인'을 눌러 주세요."
                )
                st.button("검색 결과 확인", key="guest_dart_directory_poll")
            else:
                st.session_state.pop("guest_dart_lookup_pending", None)
                st.session_state["guest_dart_search_failure"] = {
                    "query": normalized_query, "message": note,
                }

        failure = st.session_state.get("guest_dart_search_failure") or {}
        if failure.get("query") == normalized_query:
            st.warning("DART 검색 연결 실패: " + failure.get("message", "외부 서비스 오류"))
            st.info(
                "검색어는 유지됩니다. 다시 검색하거나 입력한 기업명으로 자료 미확인 체험을 "
                "시작할 수 있습니다. 공식 재무조회는 기업 확인 후 가능합니다."
            )
            if st.button(
                "입력한 기업명으로 체험 시작 (공식 정보 미확인) →",
                key="guest_dart_name_only_start",
                use_container_width=True,
            ):
                _prepare_guest_company({
                    "corp_name": str(query or "").strip(),
                    "corp_code": "", "stock_code": "",
                }, verified=False)
                return
            with st.expander("DART 기업 고유번호를 알고 있다면 직접 확인", expanded=False):
                code = st.text_input(
                    "DART 기업 고유번호 (8자리)",
                    key="guest_dart_manual_code",
                    placeholder="공식 DART에서 확인한 8자리 번호",
                    max_chars=8,
                )
                if st.button("고유번호로 기업개황 확인", key="guest_dart_manual_verify"):
                    if not re.fullmatch(r"\d{8}", str(code or "")):
                        st.warning("8자리 공식 DART 기업 고유번호를 입력해 주세요.")
                    else:
                        try:
                            raw = _json("company.json", api_key, corp_code=code)
                            from analysis_modules.dart_company_profile import (
                                normalized_corp_name, parse_company_overview,
                            )
                            official_name = str(raw.get("corp_name") or "").strip()
                            selected = {
                                "corp_name": official_name,
                                "corp_code": code,
                                "stock_code": str(raw.get("stock_code") or ""),
                            }
                            profile = parse_company_overview(raw, code, query)
                            _prepare_guest_company(selected, profile)
                            return
                        except DartError as exc:
                            st.warning("공식 고유번호 조회 실패: " + str(exc))

        pending = st.session_state.get("guest_dart_pending_direct") or {}
        if pending.get("query") == normalized_query:
            if st.button(
                "공식 조회 없이 이 기업으로 체험 시작 (자료 미확인) →",
                key="guest_dart_start_unverified",
                use_container_width=True,
            ):
                candidate = {
                    "corp_name": pending["corp_name"],
                    "corp_code": pending["corp_code"],
                    "stock_code": "",
                }
                _prepare_guest_company(candidate, verified=False)
                return

        matches = st.session_state.get("guest_dart_matches") or []
        if st.session_state.get("guest_dart_search_query") != normalized_query:
            # Do not accidentally prepare a stale company after changing query.
            matches = []
        if not matches:
            return

        choices = [
            f"{item['corp_name']} · {item['corp_code']} ({item['stock_code'] or '비상장'})"
            for item in matches
        ]
        label = st.selectbox("공시 법인 선택", choices, key="guest_dart_chosen_corp")
        selected = matches[choices.index(label)]
        local_unverified = bool(st.session_state.get("guest_dart_local_unverified"))
        if local_unverified:
            st.info(f"기업목록은 {LOCAL_INDEX_AS_OF} 기준 공개 자료입니다. 아직 실시간 DART 기업개황으로 확인하지 않았습니다.")
            st.caption("기업을 선택하고 분석을 시작하면 공식 DART 기업개황을 실시간으로 확인합니다.")
        else:
            st.caption("검색한 기업을 확인하고 아래 버튼을 누르면 분석 화면으로 이동합니다.")
        if st.button("선택한 기업으로 분석 시작 →", key="guest_dart_prepare",
                     type="primary", use_container_width=True):
            # Selecting a dated-index company now verifies the official DART
            # overview via the live Supabase pg_net relay BEFORE entering B/C.
            # Do not silently classify unverified public crosswalk data as real.
            try:
                with st.spinner("공식 DART 기업개황 실시간 확인 중입니다..."):
                    raw = _json("company.json", api_key, corp_code=selected["corp_code"])
                    from analysis_modules.dart_company_profile import normalized_corp_name
                    official_name = str(raw.get("corp_name") or "").strip()
                    profile = parse_company_overview(
                        raw, selected["corp_code"], selected["corp_name"],
                        expected_stock_code=selected.get("stock_code"),
                    )
                confirmed = {
                    "corp_name": official_name,
                    "corp_code": selected["corp_code"],
                    "stock_code": str(raw.get("stock_code") or ""),
                }
                _prepare_guest_company(confirmed, profile, verified=True)
                return
            except DartError as exc:
                st.session_state["guest_dart_selection_failed"] = {
                    "corp_code": selected["corp_code"], "corp_name": selected["corp_name"],
                    "message": str(exc),
                }
                st.warning("기업개황 실시간 확인 실패: " + str(exc))
                st.info("검색 결과는 유지됩니다. 다시 시도하거나 공식 정보 미확인 상태로 체험할 수 있습니다.")
        failed = st.session_state.get("guest_dart_selection_failed") or {}
        if (failed.get("corp_code") == selected["corp_code"]
                and failed.get("corp_name") == selected["corp_name"]):
            if st.button("공식 정보 미확인 상태로 체험 시작 →",
                         key="guest_dart_selection_unverified",
                         use_container_width=True):
                _prepare_guest_company(selected, verified=False)
                return
