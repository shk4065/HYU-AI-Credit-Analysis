"""Optional peer comparison using reviewer-supplied, sourced financial ratios.

This module does not obtain industry benchmarks or contact external APIs.
It never persists comparison records to Supabase or reads another account.
"""
import math

import streamlit as st

METRICS = (
    ("revenue_growth_rate", "매출액 증가율"),
    ("operating_margin", "영업이익률"),
    ("debt_ratio", "부채비율"),
    ("current_ratio", "유동비율"),
)


def percentage(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(str(value).strip().replace("%", "").replace(",", ""))
    except (ValueError, TypeError):
        return None
    return number if math.isfinite(number) else None


def compare_ratios(target, peer):
    """Return comparable values and arithmetic differences in percentage points."""
    own = target if isinstance(target, dict) else {}
    other = peer if isinstance(peer, dict) else {}
    output = []
    for code, label in METRICS:
        left = percentage(own.get(code))
        right = percentage(other.get(code))
        if left is None or right is None:
            continue
        output.append({
            "metric": label,
            "company": left,
            "peer": right,
            "difference_pp": round(left - right, 2),
        })
    return output


def render_peer_comparison(financial_result, company_info, company_id):
    if not company_id or not isinstance(financial_result, dict):
        return
    # Streamlit does not support nested expanders. Use a plain parent container.\n    with st.container():\n        st.markdown("#### 동종업계 재무비율 비교")
        st.caption(
            "한국은행 공식 업종 평균과 개별 DART 기업을 비교할 수 있습니다. 공개 재무제표에서 직접 확인한 "
            "비교기업의 4대 비율을 입력하면 차이(퍼센트포인트)를 계산합니다. "
            "입력 내용은 현재 브라우저 세션에서만 사용하며 DB에 저장되지 않습니다."
        )
        from bok_benchmark_ui import render_bok_benchmark
        render_bok_benchmark(financial_result, company_info, company_id)
        st.divider()
        from official_peer_comparison import render_official_peer_comparison
        with st.expander("개별 경쟁사 Open DART 비교", expanded=False):
            render_official_peer_comparison(financial_result, company_info, company_id)
        with st.expander("수동 비교 입력하기 (공식 데이터 조회가 어려울 때)", expanded=False):
            st.caption("공시 원문에서 확인한 비교기업 수치를 직접 입력하는 대체 방법입니다. "
                       "기존 재무자료는 변경하지 않습니다.")
            industry = str(company_info.get("industry") or "").strip()
            current_years = financial_result.get("financial_years") or []
            if not isinstance(current_years, (tuple, list)):
                current_years = []
            current_year = str(current_years[-1]) if current_years else ""
            st.caption("분석 대상 업종: " + (industry or "미확인 · 동종 업종 여부를 먼저 확인하세요"))
            st.caption("분석 대상 회계연도: " + (current_year or "미확인 · 공시 원문으로 기준연도를 확인하세요"))
            scope = str(company_id)
            peer_name = st.text_input("비교기업명", key=f"peer_name_{scope}", placeholder="동종 업종의 공개 공시 기업")
            peer_industry = st.text_input("비교기업 업종/업종코드", key=f"peer_industry_{scope}")
            peer_year = st.text_input("비교기업 회계연도 (4자리)", key=f"peer_year_{scope}", placeholder="예: 2025")
            peer_basis = st.selectbox("비교기업 재무제표 기준", ["선택하지 않음", "연결(CFS)", "별도(OFS)"],
                                       key=f"peer_basis_{scope}")
            target_basis = st.selectbox(
                "분석 대상의 재무제표 기준 (원문 확인)",
                ["선택하지 않음", "연결(CFS)", "별도(OFS)"],
                key=f"target_basis_{scope}",
            )
            source_url = st.text_input(
                "비교기업 출처 URL 또는 공시 접수번호",
                key=f"peer_source_{scope}",
                placeholder="확인한 공식 사업보고서/재무제표 출처",
            )
            st.markdown("**비교기업의 원문 대조된 재무비율 입력(%)**")
            peer = {}
            for code, label in METRICS:
                raw = st.text_input(
                    f"{label} (%)", key=f"peer_ratio_{scope}_{code}", placeholder="원문 대조 후 입력"
                )
                peer[code] = percentage(raw)

            if not st.button("동종 기업 재무비율 비교", key=f"compare_peer_{scope}", use_container_width=True):
                return
            target = financial_result.get("indicators") or {}
            if not peer_name.strip() or not source_url.strip():
                st.warning("비교기업 이름과 공식 출처를 입력한 후 비교해 주세요.")
                return
            if not industry or not peer_industry.strip() or industry.strip() != peer_industry.strip():
                st.warning("업종 표기가 일치하지 않거나 확인되지 않았습니다. 동일 업종/업종코드 기준을 먼저 확인해 주세요.")
                return
            if not current_year or peer_year.strip() != current_year:
                st.warning("회계연도가 일치하지 않습니다. 비교기업의 동일 기준연도 재무비율을 입력해 주세요.")
                return
            if peer_basis == "선택하지 않음" or peer_basis != target_basis:
                st.warning("연결/별도 재무제표 기준을 동일하게 선택해 주세요.")
                return
            results = compare_ratios(target, peer)
            if not results:
                st.warning("서로 비교 가능한 재무비율 입력값이 없습니다.")
                return
            st.success(f"{peer_name.strip()}와 {len(results)}개 항목 비교 · 직접 입력한 출처 확인 필요")
            st.table([
                {"지표": x["metric"], "분석 기업": f"{x['company']:.2f}%",
                 "비교기업": f"{x['peer']:.2f}%",
                 "차이": f"{x['difference_pp']:+.2f}%p"}
                for x in results
            ])
            st.caption(f"비교 근거(사용자 입력): {source_url.strip()} · 업종: {industry} · 회계연도: {current_year} · {peer_basis}")
            st.info("한 기업과의 산술 비교이며 업종 전체 평균·업계 순위·신용평가 결과가 아닙니다. 입력값과 출처를 반드시 직접 대조해 주세요.")
