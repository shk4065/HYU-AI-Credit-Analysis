"""Public Bank of Korea annual industry benchmark panel.

Only source-qualified ECOS values are displayed; no manual industry averages,
no competing account records and no hidden writes to Supabase.
"""
import re

import streamlit as st

from analysis_modules.bok_industry_benchmark import (
    EcosError, compare_to_sector, fetch_ecos_sector_stats,
)
from analysis_modules.dart_company_profile import normalized_corp_name
from official_peer_comparison import official_profile


@st.cache_data(ttl=86400, show_spinner=False)
def cached_industry_stats(ecos_key, year, code):
    return fetch_ecos_sector_stats(ecos_key, year, code)


def render_bok_benchmark(financial_result, company_info, company_id):
    scope = str(company_id or "")
    with st.expander("한국은행 공식 업종 평균 대비 +/− 차이", expanded=True):
        st.caption(
            "한국은행 기업경영분석(비금융 영리법인기업) 공식 연간 업종별 통계를 이용합니다. "
            "분석기업의 개별 DART 재무제표와 통계 모집단·연결 기준은 다를 수 있으므로 참고용입니다."
        )
        verified = st.session_state.get(f"dart_verified_corp_{scope}") or {}
        company_name = str(company_info.get("company_name") or "")
        if not (isinstance(verified, dict)
                and re.fullmatch(r"\d{8}", str(verified.get("corp_code") or ""))
                and normalized_corp_name(company_name)
                and normalized_corp_name(company_name) == normalized_corp_name(verified.get("corp_name"))):
            st.info("정확한 업종 분류를 위해 먼저 DART에서 분석 기업을 선택해 주세요.")
            return
        years = financial_result.get("financial_years") or []
        if not isinstance(years, (list, tuple)) or not years:
            st.info("재무분석의 회계연도를 확인해 주세요.")
            return
        try:
            year = max(int(y) for y in years)
        except (ValueError, TypeError):
            st.info("회계연도가 올바르지 않습니다.")
            return
        try:
            ecos_key = str(st.secrets.get("ECOS_API_KEY", "") or "").strip()
            dart_key = str(st.secrets.get("DART_API_KEY", "") or "").strip()
        except Exception:
            ecos_key, dart_key = "", ""
        if not ecos_key:
            st.info(
                "한국은행 공식 업종 평균 자동 조회 준비가 필요합니다. "
                "운영자가 ECOS Open API 인증키를 Streamlit Secrets의 ECOS_API_KEY로 등록하면 이용할 수 있습니다."
            )
            st.link_button("한국은행 ECOS API 키 발급 안내", "https://ecos.bok.or.kr/api/")
            return
        if not dart_key:
            st.warning("공식 업종 식별에 필요한 DART_API_KEY가 설정되어 있지 않습니다.")
            return

        identity = (str(verified["corp_code"]), company_name, year)
        result_key = f"bok_sector_results_{scope}"
        if st.button("한국은행 공식 업종 평균 자동 조회", key=f"bok_sector_lookup_{scope}",
                     type="primary", use_container_width=True):
            st.session_state.pop(result_key, None)
            try:
                with st.spinner("DART 업종 분류와 한국은행 ECOS 공식 통계를 확인하고 있습니다..."):
                    profile = official_profile(dart_key, identity[0])
                    if normalized_corp_name(profile.get("corp_name")) != normalized_corp_name(company_name):
                        raise EcosError("공식 DART 기업개황의 기업명이 선택한 회사와 일치하지 않습니다.")
                    industry_code = str(profile.get("induty_code") or "").strip()
                    official = cached_industry_stats(ecos_key, year, industry_code)
                    compared = compare_to_sector(financial_result.get("indicators") or {}, official)
                    if not compared:
                        raise EcosError("동일 회계연도의 비교 가능한 공식 재무지표가 없습니다.")
                    st.session_state[result_key] = {
                        "identity": identity,
                        "industry_code": industry_code,
                        "rows": compared,
                        "sources": official,
                    }
            except EcosError as exc:
                st.warning(str(exc))
            except Exception as exc:
                # No raw exception details: ECOS token may appear in exception messages.
                st.warning(f"한국은행 업종 통계 조회에 실패했습니다 ({type(exc).__name__}). 원본 분석 결과는 유지됩니다.")

        saved = st.session_state.get(result_key) or {}
        if saved.get("identity") != identity:
            return

        rows = saved["rows"]
        broad = any(len(row["sector_code"]) == 3 for row in rows)  # C + 2-digit KSIC
        code_labels = ", ".join(sorted({row["sector_code"] for row in rows}))
        st.success(f"한국은행 공식 통계 확인 · {year}년 · 분류 {code_labels}")
        st.table([
            {"지표": row["metric"],
             "분석 기업": f"{row['company']:.2f}%",
             "공식 업종 평균": f"{row['sector']:.2f}%",
             "평균 대비": f"{row['difference_pp']:+.2f}%p"}
            for row in rows
        ])
        if broad:
            st.warning("일부 항목은 DART 세부 업종보다 넓은 산업중분류(C + 두 자리)에 해당합니다. 정확한 세부업종 평균으로 해석하지 마세요.")
        st.caption(
            "자료: 한국은행 ECOS 기업경영분석 연간 업종별 통계 · 통계표 코드: " +
            ", ".join(sorted({row["table_code"] or "미확인" for row in rows})) +
            f" · DART 업종코드: {saved['industry_code']} · 회계연도: {year}"
        )
        st.info(
            "+/−는 재무비율의 퍼센트포인트 차이이며, 특히 부채비율·유동비율은 "
            "높고 낮음만으로 좋은 기업·나쁜 기업을 판정할 수 없습니다. "
            "한국은행의 집계 기준과 해당 기업 연결/별도 재무제표 기준이 다를 수 있습니다."
        )
        st.link_button(
            "한국은행 2025년 기업경영분석 공식 통계편",
            "https://www.bok.or.kr/portal/bbs/P0000599/view.do?menuNo=200455&nttId=11065774",
        )
