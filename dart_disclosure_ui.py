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

    st.markdown("#### 기업분석 원본 우선순위")
    options = ["DART 공시 원문 (기본)"]
    if has_pdf:
        options.append("업로드 PDF (보완 자료)")
    if st.session_state.get("access_mode") == "guest" and financial_result:
        options.append("확인된 재무정보만 (제한 분석)")
    chosen = st.radio(
        "C 기업분석에 사용할 자료",
        options, horizontal=True,
        key=f"c_dart_source_mode_{scope}",
        help="DART 공시를 우선 사용합니다. 공시 자료를 확보하지 못하면 PDF 또는 재무정보만을 선택할 수 있습니다.",
    )
    if chosen.startswith("업로드 PDF"):
        st.info("PDF 분석을 선택했습니다. 이 경로에서는 기존 PDF 원문 선택 및 분석을 사용합니다.")
        return {"mode": "pdf"}
    if chosen.startswith("확인된"):
        st.warning("기업 사업자료를 사용하지 않고 B 재무분석 정보만 분석합니다. 다섯 사업 평가항목은 확인 불가로 표시합니다.")
        return {"mode": "limited"}

    st.caption(
        "전자공시시스템의 실제 사업보고서 원문에서 '사업의 내용'을 추출합니다. "
        "공시 원문을 Gemini에 보내기 전에 기업·연도·접수번호를 확인해 주세요."
    )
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
        f"{r['year']}년 · {r['report_nm']} · {r['rcept_dt']} · {r['rcept_no']}"
        for r in filings
    ]
    preferred = next((i for i, r in enumerate(filings) if r["year"] == expected_year), 0)
    choice = st.selectbox(
        "DART 사업보고서 원문 선택 (정정공시 포함)",
        labels, index=preferred,
        key=f"c_dart_annual_filing_{scope}",
    )
    picked = filings[labels.index(choice)]
    st.link_button("선택한 DART 공시 원문 확인", picked["url"])
    mismatched_year = expected_year is not None and picked["year"] != expected_year
    if mismatched_year:
        st.warning(
            f"B 재무분석의 당기 연도는 {expected_year}년, 선택한 공시는 {picked['year']}년입니다. "
            "서로 다른 연도의 정보를 혼합하지 않도록 원문 가져오기를 차단했습니다."
        )
    if st.button(
        "DART 사업보고서 사업내용 가져오기 (AI 호출 전)",
        disabled=mismatched_year, key=f"c_dart_download_{scope}",
    ):
        try:
            with st.spinner("공식 사업보고서의 사업내용 원문을 가져오는 중..."):
                source = download_business_source(
                    key, code, picked,
                    expected_year=expected_year,
                )
            st.session_state[f"c_dart_primary_document_{scope}"] = source
            st.success("DART 사업보고서 원문을 가져왔습니다. 아래 '기업분석 실행'을 누르면 Gemini 분석을 진행합니다.")
        except DartError as error:
            st.session_state.pop(f"c_dart_primary_document_{scope}", None)
            st.warning("원문 가져오기 실패: " + str(error))
    source = st.session_state.get(f"c_dart_primary_document_{scope}") or {}
    if (source.get("corp_code") != code
            or source.get("rcept_no") != picked["rcept_no"]
            or source.get("year") != picked["year"]
            or not source.get("source_text")):
        st.info("선택한 공시 원문을 아직 불러오지 않았습니다. 위의 원문 가져오기 버튼을 사용해 주세요.")
        return {"mode": "dart"}

    st.success(
        f"DART 원문 사용 준비 완료 · {source['year']}년 사업보고서 · "
        f"접수번호 {source['rcept_no']}"
    )
    st.caption(
        "기업분석에는 DART '사업의 내용'에서 추출한 근거만 사용합니다. "
        "일부 기술·시장 정보가 본문에 없는 경우 확인 불가로 표시해야 합니다."
    )
    return {"mode": "dart", "document": source}
