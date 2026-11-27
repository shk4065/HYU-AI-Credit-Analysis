"""Streamlit form connecting verified two-year data to B's financial module."""
from datetime import date

import streamlit as st

from analysis_modules.financial_integration import (
    METRIC_FIELDS,
    UNITS,
    build_financial_payload,
    run_confirmed_financial_analysis,
)


def _display_amount(record, key):
    value = record.get(key)
    return "" if value is None else str(value)


def render_financial_entry(company_id, company_name):
    """Calculate in the current browser session. Never write to Supabase here."""
    if not company_id:
        st.info("먼저 기업자료를 등록하거나 저장된 기업을 선택해 주세요.")
        return

    current_data = st.session_state.get("financial_data") or {}
    if current_data.get("company_id") != company_id:
        current_data = {}
    records = current_data.get("financials") or []
    records_by_year = {
        row.get("year"): row for row in records if isinstance(row, dict)
    }
    today = date.today().year
    start_previous = records[0].get("year", today - 2) if len(records) >= 2 else today - 2
    start_current = records[1].get("year", today - 1) if len(records) >= 2 else today - 1
    default_unit = current_data.get("unit", "천원")
    if default_unit not in UNITS:
        default_unit = "천원"

    with st.expander("재무비율 계산 — B팀 모듈 연결", expanded=not bool(st.session_state.get("financial_analysis_result"))):
        st.caption("원본 재무제표에서 확인한 2개년 수치를 입력하세요. "
                   "연결/별도 기준과 금액 단위는 반드시 두 연도에서 같아야 합니다. "
                   "빈칸은 0원이 아닌 미확인 값으로 처리합니다.")
        st.info("PDF의 자동 추출 금액은 검증 전 후보입니다. 숫자를 자동으로 확정하거나 저장하지 않습니다.")
        scope = str(company_id)
        with st.form("b_financial_form_" + scope):
            col_prev, col_curr = st.columns(2)
            with col_prev:
                previous_year = st.number_input(
                    "전기 연도", min_value=1900, max_value=today,
                    value=int(start_previous), step=1,
                    key=f"b_fin_{scope}_previous_year",
                )
            with col_curr:
                current_year = st.number_input(
                    "당기 연도", min_value=1900, max_value=today,
                    value=int(start_current), step=1,
                    key=f"b_fin_{scope}_current_year",
                )
            unit = st.selectbox(
                "금액 단위 (두 연도 공통)", UNITS,
                index=UNITS.index(default_unit), key=f"b_fin_{scope}_unit",
            )
            previous = records_by_year.get(previous_year, {})
            current = records_by_year.get(current_year, {})
            previous_values, current_values = {}, {}
            col_prev, col_curr = st.columns(2)
            for field, label in METRIC_FIELDS:
                with col_prev:
                    previous_values[field] = st.text_input(
                        f"전기 {label}", value=_display_amount(previous, field),
                        placeholder="예: 1,200", key=f"b_fin_{scope}_prev_{field}",
                    )
                with col_curr:
                    current_values[field] = st.text_input(
                        f"당기 {label}", value=_display_amount(current, field),
                        placeholder="예: 1,350", key=f"b_fin_{scope}_curr_{field}",
                    )
            reviewed = st.checkbox(
                "원본 재무제표의 연도, 연결/별도 기준, 단위 및 입력 수치를 확인했습니다.",
                key=f"b_fin_{scope}_confirmed",
            )
            submitted = st.form_submit_button("B 재무분석 실행", use_container_width=True)

        if submitted:
            if not reviewed:
                st.warning("원본 자료와 수치를 대조한 후 확인 항목에 체크해 주세요.")
                return
            try:
                payload = build_financial_payload(
                    company_id=company_id, company_name=company_name,
                    previous_year=previous_year, current_year=current_year,
                    unit=unit, previous_values=previous_values,
                    current_values=current_values,
                )
                result = run_confirmed_financial_analysis(payload)
            except (ValueError, TypeError) as exc:
                st.error(str(exc))
                return

            # Keep both results only in the current session until the user
            # explicitly chooses the existing DB save button.
            st.session_state["financial_data"] = payload
            st.session_state["financial_analysis_result"] = result
            st.success("B팀 재무분석을 완료했습니다. 저장하려면 아래 별도 저장 버튼을 눌러 주세요.")
            st.rerun()
