"""DART-first, PDF-second C evidence selector for Streamlit.

One selected enterprise per session. No database writes; the user must
explicitly download a DART document before it is sent to Gemini.
"""
import re

import streamlit as st

from analysis_modules.dart_api import DartError
from analysis_modules.dart_disclosure import annual_filings, download_business_source


def _normalized(name):
    name = re.sub(r"주식회사|㈜|\(주\)", "", str(name or ""), flags=re.I)
    return re.sub(r"[^0-9a-z가-힣]", "", name.lower())


def _verified_dart_corp(scope, company_name):
    info = st.session_state.get(f"dart_verified_corp_{scope}")
    if not isinstance(info, dict):
        # Existing guest sessions created before this integration already
        # retain one vetted selection in dart_matches_<guest-id>.
        choices = st.session_state.get(f"dart_matches_{scope}") or []
        if len(choices) == 1:
            info = choices[0]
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

    st.markdown("**분석 자료 선택**")
    options = ["DART 공시 원문 (기본)"]
    if has_pdf:
        options.append("업로드 PDF (보완 자료)")
    if st.session_state.get("access_mode") == "guest" and financial_result:
        options.append("확인된 재무정보만 (제한 분석)")
    chosen = st.radio(
        "분석에 사용할 자료",
        options, horizontal=True,
        key=f"c_dart_source_mode_{scope}",
        help="DART 공시를 우선 사용합니다. 공시 자료를 확보하지 못하면 PDF 또는 재무정보만을 선택할 수 있습니다.",
    )
    if chosen.startswith("업로드 PDF"):
        st.caption("업로드한 PDF를 분석합니다.")
        return {"mode": "pdf"}
    if chosen.startswith("확인된"):
        st.warning("재무정보만 분석합니다. 사업·기술 등은 평가할 수 없습니다.")
        return {"mode": "limited"}

    st.caption("사업보고서에서 사업내용을 가져옵니다. 기업·연도를 확인해 주세요.")
    years = financial_result.get("financial_years", []) if isinstance(financial_result, dict) else []
    expected_year = int(years[-1]) if len(years) >= 2 else None
    try:
        filings = _annual_index(key, code)
    except DartError as error:
        st.warning("DART 사업보고서 목록 조회 실패: " + str(error))
        return {"mode": "dart"}
    if not filings:
        st.info("최근 5년간 이 기업의 사업보고서를 찾지 못했습니다. PDF 분석을 이용해 주세요.")
        return {"mode": "dart"}
    labels = [
        f"{r['year']}년 · {r['report_nm']} · 접수 {r['rcept_dt'][:4]}-{r['rcept_dt'][4:6]}-{r['rcept_dt'][6:8]} · {r['rcept_no']}"
        for r in filings
    ]
    preferred = next((i for i, r in enumerate(filings) if r["year"] == expected_year), 0)
    choice = st.selectbox(
        "사업보고서 선택",
        labels, index=preferred,
        key=f"c_dart_annual_filing_{scope}",
    )
    picked = filings[labels.index(choice)]
    st.link_button("공시 원문 열기", picked["url"])
    mismatched_year = expected_year is not None and picked["year"] != expected_year
    if mismatched_year:
        st.warning(
            f"B 재무분석의 당기 연도는 {expected_year}년, 선택한 공시는 {picked['year']}년입니다. "
            "서로 다른 연도의 정보를 혼합하지 않도록 원문 가져오기를 차단했습니다."
        )
    if st.button(
        "사업내용 가져오기",
        disabled=mismatched_year, key=f"c_dart_download_{scope}",
    ):
        try:
            with st.spinner("공식 사업보고서의 사업내용 원문을 가져오는 중..."):
                source = download_business_source(
                    key, code, picked,
                    expected_year=expected_year,
                )
            st.session_state[f"c_dart_primary_document_{scope}"] = source
            st.success("사업내용을 가져왔습니다. 아래에서 분석을 실행하세요.")
        except DartError as error:
            st.session_state.pop(f"c_dart_primary_document_{scope}", None)
            st.warning("원문 가져오기 실패: " + str(error))
    source = st.session_state.get(f"c_dart_primary_document_{scope}") or {}
    if (source.get("corp_code") != code
            or source.get("rcept_no") != picked["rcept_no"]
            or source.get("year") != picked["year"]
            or not source.get("source_text")):
        st.caption("사업내용을 가져오면 기업분석을 시작할 수 있습니다.")
        return {"mode": "dart"}

    st.success(
        f"원문 준비 완료 · {source['year']}년 사업보고서 · 접수번호 {source['rcept_no']}"
    )

    return {"mode": "dart", "document": source}
