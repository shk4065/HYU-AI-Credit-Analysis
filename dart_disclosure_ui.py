"""DART-first, PDF-second C evidence selector for Streamlit.

One selected enterprise per session. No database writes; the user must
explicitly download a DART document before it is sent to Gemini.
"""
import re
import hashlib
import json

import streamlit as st

from analysis_modules.dart_api import DartError
import importlib
import analysis_modules.dart_disclosure as dart_disclosure
if getattr(dart_disclosure, "DISCLOSURE_SOURCE_VERSION", None) != "2026-12-10-body-receipt-v1":
    dart_disclosure = importlib.reload(dart_disclosure)
annual_filings = dart_disclosure.annual_filings
download_business_source = dart_disclosure.download_business_source
business_body_filing = dart_disclosure.business_body_filing
download_selected_business_source = dart_disclosure.download_selected_business_source

DISCLOSURE_UI_VERSION = "2026-12-10-official-disclosure-v8"


def _normalized(name):
    name = re.sub(r"주식회사|㈜|\(주\)", "", str(name or ""), flags=re.I)
    return re.sub(r"[^0-9a-z가-힣]", "", name.lower())


def _verified_dart_corp(scope, company_name):
    info = st.session_state.get(f"dart_verified_corp_{scope}")
    # A local company directory candidate is not a live verified entity.
    # Do not infer verified identity from exactly one search result.
    if not isinstance(info, dict):
        return None
    from analysis_modules.dart_company_profile import verified_company_name_matches
    if not verified_company_name_matches(info, company_name):
        return None
    code = str(info.get("corp_code") or "")
    return code if re.fullmatch(r"\d{8}", code) else None


@st.cache_data(ttl=3600, show_spinner=False)
def _annual_index(api_key, code):
    return annual_filings(api_key, code)


def render_dart_primary_source(scope, company_name, financial_result, has_pdf):
    """Return selected mode and a verified DART narrative if downloaded.

    The current file-based flow is never modified here. If no DART identity is
    available, use the existing PDF flow (or the prior financial-only mode).
    """
    code = _verified_dart_corp(scope, company_name)
    try:
        key = str(st.secrets.get("DART_API_KEY", "") or "").strip()
    except Exception:
        key = ""
    if not code or not key:
        if has_pdf:
            st.caption(
                "DART 기업번호/인증키가 확인되지 않아 기존 PDF 원본으로 분석합니다. "
                "DART를 우선 이용하려면 위의 DART 기업 검색에서 동일 법인을 선택해 주세요."
            )
        return {"mode": "pdf" if has_pdf else "limited"}

    # One compact source selector. DART is preferred; alternate modes remain
    # available without filling the entire screen with explanatory text.
    options = ["DART 사업보고서"]
    if has_pdf:
        options.append("업로드 PDF")
    if st.session_state.get("access_mode") == "guest" and financial_result:
        options.append("재무정보만")
    choice_key = f"c_dart_source_choice_v2_{scope}"
    chosen = st.selectbox(
        "분석 자료",
        options, index=0,
        key=choice_key,
        help="기본은 DART 사업보고서입니다. 원문이 없으면 PDF 또는 재무정보만을 선택할 수 있습니다.",
    )
    if chosen == "업로드 PDF":
        return {"mode": "pdf"}
    if chosen == "재무정보만":
        st.caption("재무정보만 분석하며 사업·기술·시장 경쟁력은 평가하지 않습니다.")
        return {"mode": "limited"}

    years = financial_result.get("financial_years", []) if isinstance(financial_result, dict) else []
    expected_year = int(years[-1]) if len(years) >= 2 else None

    # Rendering this page must not make a blocking network request. The
    # disclosure list API and XML ZIP are optional, explicit user actions.
    # A slow DART host previously kept the ② AI analysis button invisible.
    filings_key = f"c_dart_filings_{scope}"
    stored = st.session_state.get(filings_key) or {}
    if stored.get("corp_code") != code:
        stored = {}
        st.session_state.pop(filings_key, None)
    error_key = f"c_dart_list_error_{scope}"
    previous_error = st.session_state.get(error_key)
    if previous_error and previous_error[0] == code:
        st.warning("이전 공시 조회 실패: " + previous_error[1])
    with st.container():
        for alternate, label in (
            ("업로드 PDF", "업로드한 PDF로 기업분석"),
            ("재무정보만", "재무정보만 분석 (사업·기술·시장 제외)"),
        ):
            if alternate in options:
                st.button(
                    label, key=f"{choice_key}_{alternate}",
                    on_click=st.session_state.__setitem__,
                    args=(choice_key, alternate), use_container_width=True,
                )
        if not has_pdf and "재무정보만" not in options:
            st.caption("공시가 열리지 않으면 같은 기업의 공개 사업보고서 PDF를 업로드해 분석할 수 있습니다.")
    if not stored and not previous_error:
        st.info("기업분석 자료 준비: 사업보고서 목록은 아직 조회하지 않았습니다.")
    if st.button("DART 사업보고서 목록 조회", key=f"c_dart_list_button_{scope}"):
        try:
            with st.spinner("사업보고서 목록 확인 중입니다. DART 응답이 느릴 수 있습니다..."):
                filings = _annual_index(key, code)
            st.session_state[filings_key] = {"corp_code": code, "filings": filings}
            stored = st.session_state[filings_key]
            st.session_state.pop(error_key, None)
        except DartError as error:
            st.session_state[error_key] = (code, str(error))
            st.warning("DART 사업보고서 목록 조회 실패: " + str(error))
            st.info("위 대체 자료를 선택하거나 DART 조회를 다시 시도해 주세요.")
    if not stored:
        st.caption("사업보고서 목록 조회 후 원문을 선택해 가져오면 AI 기업분석을 실행할 수 있습니다.")
        return {"mode": "dart"}
    filings = stored.get("filings") or []
    if not filings:
        st.info("최근 5년간 이 기업의 사업보고서를 찾지 못했습니다. 다른 자료를 이용해 주세요.")
        return {"mode": "dart"}
    # Keep the list legible. Every option remains unambiguously tied to the
    # official receipt, and the full receipt is exposed under source details.
    labels = []
    for report in filings:
        date_text = str(report["rcept_dt"])
        readable_date = f"{date_text[:4]}.{date_text[4:6]}.{date_text[6:8]}"
        correction = " · 정정" if "정정" in report["report_nm"] else ""
        labels.append(
            f"{report['year']}년 사업보고서{correction} · {readable_date} "
            f"· {report['rcept_no'][-6:]}"
        )
    preferred = next((i for i, report in enumerate(filings)
                      if report["year"] == expected_year), 0)
    choice = st.selectbox(
        "사업보고서",
        labels, index=preferred,
        key=f"c_dart_annual_filing_v2_{scope}",
    )
    picked = filings[labels.index(choice)]
    mismatched_year = expected_year is not None and picked["year"] != expected_year
    if mismatched_year:
        st.warning(
            f"재무분석 기준 {expected_year}년과 선택한 공시 {picked['year']}년이 다릅니다. "
            "같은 연도의 보고서를 선택해 주세요."
        )

    st.link_button("DART 공시 원문 직접 열기", picked["url"], use_container_width=True)
    source_key = f"c_dart_primary_document_{scope}"

    def _load_selected_report():
        try:
            with st.spinner("사업보고서 원문을 불러오는 중..."):
                fetched = download_selected_business_source(
                    key, code, picked, filings, expected_year=expected_year,
                )
            st.session_state[source_key] = fetched
        except DartError as error:
            # Never fall back to a document from another receipt on failure.
            st.session_state.pop(source_key, None)
            st.error("사업내용을 가져오지 못했습니다: " + str(error))

    def _selected_document():
        existing = st.session_state.get(source_key) or {}
        body = business_body_filing(picked, filings, code, expected_year if not mismatched_year else None)
        if (existing.get("corp_code") == code
                and (existing.get("selected_rcept_no") or existing.get("rcept_no")) == picked["rcept_no"]
                and existing.get("rcept_no") == body["rcept_no"]
                and existing.get("year") == picked["year"]
                and existing.get("source_text")):
            return existing
        return None

    source = _selected_document()
    if source:
        st.success("① 사업내용 준비 완료")
    elif st.button(
        "① 사업내용 가져오기", disabled=mismatched_year,
        key=f"c_dart_download_{scope}", use_container_width=True,
    ):
        _load_selected_report()
        source = _selected_document()
        if source:
            st.success("① 사업내용 준비 완료")

    with st.expander("공시 원문·상세정보", expanded=False):
        st.caption(f"접수번호 {picked['rcept_no']} · {picked['report_nm']}")
        st.link_button("DART 공시 원문 열기", picked["url"])
        if source and st.button("사업내용 다시 가져오기", key=f"c_dart_reload_{scope}"):
            _load_selected_report()
            source = _selected_document()

    if not source:
        return {"mode": "dart"}
    if source.get("attachment_correction_receipt"):
        st.caption("첨부정정 공시의 사업보고서 본문을 사용했습니다. 정정 첨부는 별도 확인이 필요합니다.")
        st.link_button("분석에 사용한 본문 열기", source["url"])

    return {"mode": "dart", "document": source}


def _matching_filings(filings, code, expected_year):
    """Newest verified annual report for the B fiscal year; never another issuer."""
    valid = [row for row in filings if isinstance(row, dict)
             and row.get("corp_code") == code
             and re.fullmatch(r"[0-9]{14}", str(row.get("rcept_no", "")))
             and isinstance(row.get("year"), int)
             and (expected_year is None or row["year"] == expected_year)]
    return sorted(valid, key=lambda row: (str(row.get("rcept_dt", "")), row["rcept_no"]), reverse=True)


def render_compact_dart_source(scope, company_name, financial_result, has_pdf,
                               company_result=None, api_key_configured=True):
    """One explicit click prepares an official report and authorizes the existing AI call."""
    from analysis_modules.company_source import source_fingerprint
    code = _verified_dart_corp(scope, company_name)
    try:
        key = str(st.secrets.get("DART_API_KEY", "") or "").strip()
    except Exception:
        key = ""
    if not code or not key:
        return render_dart_primary_source(scope, company_name, financial_result, has_pdf)
    options = ["DART 사업보고서"]
    if has_pdf:
        options.append("업로드 PDF")
    if st.session_state.get("access_mode") == "guest" and financial_result:
        options.append("재무정보만")
    choice_key = f"c_dart_source_choice_v2_{scope}"
    years = financial_result.get("financial_years") or []
    try:
        expected_year = int(years[-1]) if years else None
    except (ValueError, TypeError):
        expected_year = None
    filings_key = f"c_dart_filings_{scope}"
    source_key = f"c_dart_primary_document_{scope}"
    stored = st.session_state.get(filings_key) or {}
    if stored.get("corp_code") != code:
        stored = {}
    candidates = _matching_filings(stored.get("filings") or [], code, expected_year)
    choice = "__auto__"
    with st.expander("분석 자료·공시 선택 (선택사항)", expanded=False):
        chosen = st.selectbox("분석 자료", options, key=choice_key)
        if chosen == "DART 사업보고서" and candidates:
            receipts = ["__auto__"] + [r["rcept_no"] for r in candidates]
            by_receipt = {r["rcept_no"]: r for r in candidates}
            def report_label(receipt):
                if receipt == "__auto__":
                    return "자동 선택 · 해당 회계연도 최신 공시"
                r = by_receipt[receipt]
                return f"{r['report_nm']} · {r['rcept_dt']} · {receipt[-6:]}"
            choice = st.selectbox("사업보고서", receipts, format_func=report_label,
                                  key=f"c_dart_compact_receipt_{scope}_{expected_year}")
    if chosen == "업로드 PDF":
        return {"mode": "pdf"}
    if chosen == "재무정보만":
        st.caption("재무정보만 분석하며 사업·기술·시장 경쟁력은 평가하지 않습니다.")
        return {"mode": "limited"}

    def pick(rows):
        return next((r for r in rows if r["rcept_no"] == choice), rows[0] if rows else None)

    picked = pick(candidates)
    def current_document(report):
        existing = st.session_state.get(source_key) or {}
        body = business_body_filing(report, candidates, code, expected_year) if report else None
        if (report and body and existing.get("corp_code") == code
                and (existing.get("selected_rcept_no") or existing.get("rcept_no")) == report["rcept_no"]
                and existing.get("rcept_no") == body["rcept_no"]
                and existing.get("year") == report["year"]
                and str(existing.get("source_text") or "").strip()):
            return existing
        return None

    source = current_document(picked)
    prior = company_result or {}
    fin_hash = hashlib.sha256(json.dumps(financial_result, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()
    already_done = bool(source and prior.get("status") == "success"
                        and prior.get("analysis_mode") in ("gemini", "openai", "groq")
                        and prior.get("financial_context_fingerprint") == fin_hash
                        and prior.get("source_document_name") == source.get("source_name")
                        and prior.get("source_text_fingerprint") == source_fingerprint(
                            source.get("source_name"), source.get("source_text"))
                        and not st.session_state.get(f"c_force_analysis_{scope}"))
    year_text = f"{expected_year}년" if expected_year is not None else "최신"
    st.caption(f"{year_text} DART 사업보고서 자동 조회 · 사업내용을 바탕으로 AI 분석")
    requested = False
    if not already_done and st.button("AI 기업분석 실행", type="primary",
                                      key=f"c_dart_one_click_{scope}",
                                      disabled=not api_key_configured, use_container_width=True):
        try:
            if not candidates:
                with st.spinner("1/3 · DART 사업보고서 목록 조회 중"):
                    filings = _annual_index(key, code)
                st.session_state[filings_key] = {"corp_code": code, "filings": filings}
                candidates = _matching_filings(filings, code, expected_year)
                picked = pick(candidates)
            if not picked:
                raise DartError(f"{year_text} 기준에 맞는 사업보고서가 없습니다. 분석 자료 선택에서 다른 자료를 이용해 주세요.")
            source = current_document(picked)
            if not source:
                with st.spinner("2/3 · 사업보고서 원문 가져오는 중"):
                    source = download_selected_business_source(key, code, picked, candidates, expected_year=expected_year)
                body = business_body_filing(picked, candidates, code, expected_year)
                if not (isinstance(source, dict) and source.get("corp_code") == code
                        and (source.get("selected_rcept_no") or source.get("rcept_no")) == picked["rcept_no"]
                        and source.get("rcept_no") == body["rcept_no"]
                        and source.get("year") == picked["year"]
                        and str(source.get("source_text") or "").strip()):
                    raise DartError("현재 기업·회계연도에 맞는 원문을 확인하지 못했습니다.")
                st.session_state[source_key] = source
            st.session_state.pop(f"c_dart_list_error_{scope}", None)
            requested = True
        except DartError as error:
            st.error("기업분석 자료 준비 실패: " + str(error))
            source = None
        except Exception:
            st.error("기업분석 자료 준비 중 오류가 발생했습니다. 다시 시도해 주세요.")
            source = None
    if source and picked:
        st.caption(f"분석 근거: {source['year']}년 사업보고서 · 접수번호 {source['rcept_no']}")
        if source.get("attachment_correction_receipt"):
            st.caption("첨부정정과 같은 회계기간의 사업보고서 본문을 사용했습니다. 정정 첨부는 분석 대상이 아닙니다.")
        with st.expander("공시 원문·상세정보", expanded=False):
            st.link_button("DART 공시 원문 열기", source["url"])
            if source.get("attachment_correction_url"):
                st.link_button("최신 첨부정정 확인", source["attachment_correction_url"])
    elif picked:
        with st.expander("공시 원문·상세정보", expanded=False):
            st.link_button("DART 공시 원문 열기", picked["url"])
    return {"mode": "dart", "compact": True, "document": source,
            "run_requested": requested}
