"""Directly display certified sector averages alongside reviewed financial metrics.

No extra button or expander is needed after financial analysis. The first
official ECOS lookup is cached and a failure is memoized per browser session.
"""
import hashlib
import re
import streamlit as st

from analysis_modules.bok_industry_benchmark import EcosError, DISPLAY_NAMES, numeric
from analysis_modules.dart_company_profile import normalized_corp_name
from bok_benchmark_ui import cached_industry_stats
from official_peer_comparison import official_profile


def automatic_benchmark(result, info, company_id):
    scope = str(company_id or "")
    verified = st.session_state.get(f"dart_verified_corp_{scope}") or {}
    name = str(info.get("company_name") or "")
    years = result.get("financial_years") or []
    if not (isinstance(verified, dict)
            and re.fullmatch(r"\d{8}", str(verified.get("corp_code") or ""))
            and normalized_corp_name(name)
            and normalized_corp_name(name) == normalized_corp_name(verified.get("corp_name"))
            and isinstance(years, (tuple, list)) and years):
        return {"status": "unavailable", "reason": "DART 기업·회계연도 확인 필요"}
    try:
        year = max(int(y) for y in years)
    except (ValueError, TypeError):
        return {"status": "unavailable", "reason": "회계연도 확인 필요"}
    try:
        ecos_key = str(st.secrets.get("ECOS_API_KEY", "") or "").strip()
        dart_key = str(st.secrets.get("DART_API_KEY", "") or "").strip()
    except Exception:
        ecos_key, dart_key = "", ""
    if not ecos_key or not dart_key:
        return {"status": "unavailable", "reason": "DART 또는 ECOS 인증키 등록 필요"}
    # Isolate per company and key revision; do not record secret values in state.
    key_id = hashlib.sha256((ecos_key + ":" + dart_key).encode("utf-8")).hexdigest()[:16]
    identity = (scope, verified["corp_code"], name, year, key_id)
    state_key = f"bok_auto_sector_{scope}"
    previous = st.session_state.get(state_key) or {}
    if previous.get("identity") == identity:
        return previous
    try:
        profile = official_profile(dart_key, verified["corp_code"])
        if normalized_corp_name(profile.get("corp_name")) != normalized_corp_name(name):
            raise EcosError("공식 DART 법인명 확인 실패")
        code = str(profile.get("induty_code") or "").strip()
        official = cached_industry_stats(ecos_key, year, code)
        if not official:
            raise EcosError("동일 연도·업종의 공식 통계 미제공")
        snapshot = {"identity": identity, "status": "success", "official": official,
                    "year": year, "industry_code": code}
    except EcosError as exc:
        snapshot = {"identity": identity, "status": "unavailable", "reason": str(exc)}
    except Exception as exc:
        snapshot = {"identity": identity, "status": "unavailable",
                    "reason": f"공식 통계 연결 오류({type(exc).__name__})"}
    st.session_state[state_key] = snapshot
    return snapshot


def render_financial_metrics_with_sector(result, info, company_id):
    indicators = result.get("indicators") or {}
    with st.spinner("한국은행 공식 업종 평균 확인 중 (최초 조회)..."):
        snapshot = automatic_benchmark(result, info, company_id)
    official = snapshot.get("official") or {}
    st.caption("분석 기업 · 공식 업종 평균 · 평균 대비 ±%p")
    with st.container(key="mobile_financial_metrics"):
        a, b = st.columns(2)
        for (code, label), column in zip(DISPLAY_NAMES.items(), (a, a, b, b)):
            own = numeric(indicators.get(code))
            item = official.get(code) or {}
            mean = numeric(item.get("value"))
            difference = f"{own - mean:+.2f}%p" if own is not None and mean is not None else None
            with column:
                st.metric(label, f"{own:.2f}%" if own is not None else "분석 자료 없음",
                          delta=difference, delta_color="off")
                st.caption(
                    f"업종 평균: {mean:.2f}% ({item.get('sector') or '분류 미확인'})"
                    if mean is not None else "업종 평균: 확인 불가"
                )
    if snapshot.get("status") == "success":
        levels = sorted({str(v.get("sector") or "") for v in official.values()})
        table_codes = sorted({str(v.get("table_code")) for v in official.values() if v.get("table_code")})
        st.caption(f"출처: 한국은행 ECOS · {snapshot['year']}년 · 업종 분류 {', '.join(levels)}"
                   + (f" · 통계표 {', '.join(table_codes)}" if table_codes else ""))
        if any(len(c) == 3 for c in levels):
            st.caption("일부 항목은 세부 업종보다 넓은 산업중분류입니다.")
    else:
        st.caption("업종 평균을 확인하지 못했습니다: " + snapshot.get("reason", "공식 자료 미제공"))
        # No button on the successful path; failure can be retried explicitly.
        if st.button("공식 평균 재조회", key=f"bok_auto_retry_{company_id}"):
            st.session_state.pop(f"bok_auto_sector_{company_id}", None)
            st.rerun()
    st.caption("※ +/−는 퍼센트포인트 차이이며 우열 판정이 아닙니다. "
               "한국은행 통계 모집단과 개별 기업의 연결/별도 재무제표 기준은 다를 수 있습니다.")
