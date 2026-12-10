"""DART-first, PDF-second C evidence selector for Streamlit.

One selected enterprise per session. No database writes; the user must
explicitly download a DART document before it is sent to Gemini.
"""
import re

import streamlit as st

from analysis_modules.dart_api import DartError
from analysis_modules.dart_disclosure import annual_filings, download_business_source

DISCLOSURE_UI_VERSION = "2026-12-10-official-disclosure-v4"


def _normalized(name):
    name = re.sub(r"주식회사|㈜|\(주\)", "", str(name or ""), flags=re.I)
    return re.sub(r"[^0-9a-z가-힣]", "", name.lower())


def _verified_dart_corp(scope, company_name):
    info = st.session_state.get(f"dart_verified_corp_{scope}")
    # A local company directory candidate is not a live verified entity.
    # Do not infer verified identity from exactly one search result.
    if not isinstance(info, dict):
        return None
    if _normalized(info.get("corp_name")) != _normalized(company_name):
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
                fetched = download_business_source(
                    key, code, picked, expected_year=expected_year,
                )
            st.session_state[source_key] = fetched
        except DartError as error:
            # Never fall back to a document from another receipt on failure.
            st.session_state.pop(source_key, None)
            st.error("사업내용을 가져오지 못했습니다: " + str(error))

    def _selected_document():
        existing = st.session_state.get(source_key) or {}
        if (existing.get("corp_code") == code
                and existing.get("rcept_no") == picked["rcept_no"]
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

    return {"mode": "dart", "document": source}
