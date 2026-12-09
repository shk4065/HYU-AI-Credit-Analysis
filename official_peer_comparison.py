"""Read-only official Open DART peer comparison, requested explicitly by the user.

The DART corporation directory does *not* contain industry codes. Accordingly
peer discovery uses name search, while same-industry eligibility is established
from both companies' official company.json induty_code values. No cohort-average
or market-wide benchmark is inferred from one selected company.
"""
import re

import streamlit as st

from analysis_modules.dart_api import DartError, _json, fetch_annual_draft, search_corporations
from analysis_modules.dart_company_profile import normalized_corp_name
from analysis_modules.financial_analysis import (
    calculate_revenue_growth, calculate_operating_margin,
    calculate_debt_ratio, calculate_current_ratio,
)
from dart_entry_ui import _directory
from peer_financial_comparison import compare_ratios


def ratios_from_dart_draft(draft):
    """Calculate B's four ratios only from exact Open DART amount pairs."""
    values = draft.get("values") or {}
    def amount(field, period):
        data = values.get(field) or {}
        raw = data.get(period)
        if raw is None:
            return None
        try:
            if not re.fullmatch(r"-?\d+", str(raw)):
                return None
            return int(raw)
        except (ValueError, TypeError):
            return None

    return {
        "revenue_growth_rate": calculate_revenue_growth(
            amount("revenue", "previous"), amount("revenue", "current")
        ),
        "operating_margin": calculate_operating_margin(
            amount("revenue", "current"), amount("operating_profit", "current")
        ),
        "debt_ratio": calculate_debt_ratio(
            amount("total_liabilities", "current"), amount("total_equity", "current")
        ),
        "current_ratio": calculate_current_ratio(
            amount("current_assets", "current"), amount("current_liabilities", "current")
        ),
    }


def verify_same_industry(target, peer, target_code, peer_code):
    """Fail closed for missing/mismatched codes, corp codes or industry IDs."""
    if not re.fullmatch(r"\d{8}", str(target_code or "")):
        raise DartError("분석 기업의 DART 고유번호가 확인되지 않습니다.")
    if not re.fullmatch(r"\d{8}", str(peer_code or "")) or target_code == peer_code:
        raise DartError("다른 공시 기업을 선택해 주세요.")
    if str(target.get("corp_code")) != str(target_code) or str(peer.get("corp_code")) != str(peer_code):
        raise DartError("DART 기업개황 고유번호가 선택 기업과 일치하지 않습니다.")
    industry = str(target.get("induty_code") or "").strip()
    peer_industry = str(peer.get("induty_code") or "").strip()
    # DART company.json can return a three-digit industry code (e.g. 264),
    # as well as four- or five-digit codes. Reject only missing/invalid codes.
    if not re.fullmatch(r"\d{3,5}", industry) or not re.fullmatch(r"\d{3,5}", peer_industry):
        raise DartError(
            "공식 DART 업종코드가 누락됐거나 형식이 올바르지 않습니다. "
            f"분석 기업: {industry or '미제공'} / 비교기업: {peer_industry or '미제공'}. "
            "공시 기업개황을 확인해 주세요."
        )
    if industry != peer_industry:
        raise DartError(
            f"두 기업의 공식 DART 업종코드가 다릅니다(분석 기업: {industry}, "
            f"비교기업: {peer_industry}). 동일 업종 비교가 필요하면 다른 기업을 선택해 주세요."
        )
    return industry


@st.cache_data(ttl=3600, show_spinner=False)
def official_profile(api_key, corp_code):
    # The official company.json response need not repeat the requested
    # corp_code. Record the validated request ID alongside its returned
    # company name; never infer an ID from fuzzy company-name matching.
    profile = _json("company.json", api_key, corp_code=corp_code)
    returned = str(profile.get("corp_code") or "")
    if returned and returned != str(corp_code):
        raise DartError("공식 기업개황에서 선택하지 않은 기업 고유번호가 반환되었습니다.")
    return {**profile, "corp_code": str(corp_code)}


@st.cache_data(ttl=3600, show_spinner=False)
def official_annual_draft(api_key, corp_code, year, basis):
    return fetch_annual_draft(api_key, corp_code, year, basis)


def render_official_peer_comparison(financial_result, company_info, company_id):
    scope = str(company_id or "")
    verified = st.session_state.get(f"dart_verified_corp_{scope}") or {}
    name = str(company_info.get("company_name") or "")
    if not (isinstance(verified, dict) and re.fullmatch(r"\d{8}", str(verified.get("corp_code") or ""))
            and normalized_corp_name(name) and
            normalized_corp_name(name) == normalized_corp_name(verified.get("corp_name"))):
        st.caption("공식 자동 비교: 분석 기업을 DART에서 정확히 선택한 뒤 이용할 수 있습니다.")
        return
    try:
        key = str(st.secrets.get("DART_API_KEY", "") or "").strip()
    except Exception:
        key = ""
    if not key:
        st.info("공식 재무 비교를 위해 DART API 키 설정이 필요합니다.")
        return

    years = financial_result.get("financial_years") or []
    if not isinstance(years, (list, tuple)) or not years:
        st.caption("재무분석의 사업연도를 확인한 뒤 비교해 주세요.")
        return
    try:
        year = int(max(years))
    except (ValueError, TypeError):
        st.caption("재무분석 연도가 유효하지 않습니다.")
        return
    if year < 2015 or year > 2100:
        st.caption("DART 지원 회계연도(2015년 이후)에서만 조회할 수 있습니다.")
        return

    st.markdown("**Open DART 공식 비교기업 자동 조회**")
    st.caption("비교기업을 이름으로 검색하고 선택하면 DART 기업개황의 업종코드와 "
               "동일 연도·연결/별도 기준의 공식 재무제표를 직접 불러와 4대 재무비율을 계산합니다.")
    basis = st.selectbox("공식 비교 재무제표 기준", ["연결(CFS)", "별도(OFS)"],
                         key=f"official_peer_basis_{scope}")
    fs_div = "CFS" if basis.startswith("연결") else "OFS"
    search = st.text_input("공식 비교기업 검색", key=f"official_peer_search_{scope}",
                           placeholder="회사명 2글자 이상")
    if st.button("DART 비교기업 찾기", key=f"official_peer_lookup_{scope}"):
        try:
            rows = search_corporations(_directory(key), search)
            st.session_state[f"official_peer_matches_{scope}"] = [
                row for row in rows if row["corp_code"] != verified["corp_code"]
            ]
        except DartError as exc:
            st.warning(str(exc))
            st.session_state.pop(f"official_peer_matches_{scope}", None)
    rows = st.session_state.get(f"official_peer_matches_{scope}") or []
    if not rows:
        st.caption("DART 기업 고유번호 목록에는 업종코드가 포함되지 않습니다. "
                   "따라서 업종 전체를 자동 열거하지 않고 선택한 기업의 공식 업종코드를 검증합니다.")
        return
    labels = [f"{row['corp_name']} · {row['corp_code']}" for row in rows]
    label = st.selectbox("비교할 공시 기업 선택", labels, key=f"official_peer_selected_{scope}")
    chosen = rows[labels.index(label)]
    identity = (verified["corp_code"], chosen["corp_code"], year, fs_div)
    result_key = f"official_peer_result_{scope}"
    saved = st.session_state.get(result_key) or {}
    if st.button("공식 기업정보·재무비율 자동 비교", key=f"official_peer_fetch_{scope}",
                 use_container_width=True):
        st.session_state.pop(result_key, None)
        try:
            with st.spinner("금융감독원 Open DART 기업개황·사업보고서 재무정보 확인 중..."):
                t = official_profile(key, verified["corp_code"])
                p = official_profile(key, chosen["corp_code"])
                industry = verify_same_industry(t, p, *identity[:2])
                if (normalized_corp_name(t.get("corp_name")) != normalized_corp_name(name)
                        or normalized_corp_name(p.get("corp_name")) != normalized_corp_name(chosen["corp_name"])):
                    raise DartError("기업명과 DART 기업개황이 일치하지 않습니다.")
                target_draft = official_annual_draft(key, verified["corp_code"], year, fs_div)
                peer_draft = official_annual_draft(key, chosen["corp_code"], year, fs_div)
                metrics = compare_ratios(ratios_from_dart_draft(target_draft),
                                         ratios_from_dart_draft(peer_draft))
                if not metrics:
                    raise DartError("두 기업의 동일 조건에서 비교 가능한 재무비율이 없습니다.")
                st.session_state[result_key] = {
                    "identity": identity, "target_name": name,
                    "peer_name": chosen["corp_name"], "industry": industry,
                    "metrics": metrics, "year": year, "basis": fs_div,
                    "target_warnings": target_draft.get("warnings") or [],
                    "peer_warnings": peer_draft.get("warnings") or [],
                }
        except (DartError, ValueError, TypeError) as exc:
            st.warning(f"공식 비교를 완료하지 못했습니다: {exc}")
        except Exception as exc:
            st.warning(f"DART 조회 중 오류가 발생했습니다 ({type(exc).__name__}). 입력자료는 변경하지 않았습니다.")

    saved = st.session_state.get(result_key) or {}
    if saved.get("identity") != identity:
        return
    st.success(f"공식 DART 업종코드 {saved['industry']} 일치 · {year}년 · {basis} 기준")
    st.table([
        {"지표": row["metric"],
         saved["target_name"]: f"{row['company']:.2f}%",
         saved["peer_name"]: f"{row['peer']:.2f}%",
         "차이": f"{row['difference_pp']:+.2f}%p"}
        for row in saved["metrics"]
    ])
    st.caption("출처: 금융감독원 Open DART company.json 및 "
               f"fnlttSinglAcntAll.json · {year}년 사업보고서(11011) · {fs_div}")
    st.caption(f"DART 고유번호: 분석 기업 {identity[0]}, 비교 기업 {identity[1]}")
    for message in (saved["target_warnings"] + saved["peer_warnings"]):
        st.warning("원문 대조 필요: " + str(message))
    st.info("이 값은 2개 기업의 공시 계정으로 계산한 비율입니다. "
            "동종업계 전체 평균·순위가 아니며, 같은 업종코드라도 사업구성 차이가 있을 수 있습니다. "
            "공시 수정 여부와 수치를 원문으로 최종 확인하세요.")
