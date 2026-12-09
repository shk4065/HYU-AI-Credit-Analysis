"""Compact, read-only workflow status summary for all Streamlit pages.

The chip status is an orientation hint, not proof of external verification.
It never loads private data, modifies an analysis, or persists to Supabase.
"""
from html import escape

import streamlit as st

STEPS = (
    ("자료", "기업자료 준비", "기업자료 업로드"),
    ("분석", "재무·기업분석", "분석 결과"),
    ("실사", "현장실사", "현장실사"),
    ("보고서", "보고서 출력", "보고서"),
)


def _for_company(state, key, scope):
    value = state.get(key) or {}
    if not isinstance(value, dict) or not scope:
        return {}
    # Old saved records may not have a scope field. Never display their
    # completion as belonging to another explicitly selected company.
    stored = value.get("company_scope") or value.get("company_id")
    if stored is not None and str(stored) != scope:
        return {}
    return value


def workflow_state(state):
    """Return safe, scoped summaries; never assume download or AI verification."""
    raw_company = state.get("company_data") or {}
    company = raw_company if isinstance(raw_company, dict) else {}
    scope = str(state.get("company_id") or company.get("company_id") or "")
    info = company.get("company_info") or {}
    basic_ready = bool(
        scope and str(company.get("company_id") or "") == scope
        and isinstance(info, dict) and str(info.get("company_name") or "").strip()
    )

    if not basic_ready:
        return {
            "ready": False, "financial": False, "company": False,
            "inspection": False, "statuses": ("대기", "대기", "대기", "대기"),
        }

    fin = _for_company(state, "financial_analysis_result", scope)
    c_result = _for_company(state, "company_analysis_result", scope)
    inspection = _for_company(state, "inspection_results", scope)
    financial_done = bool(fin and fin.get("status", "success") != "error")
    company_done = bool(
        c_result and c_result.get("status", "success") != "error"
        and c_result.get("analysis_mode") == "gemini"
    )
    inspection_done = bool(
        inspection and str(inspection.get("company_scope") or "") == scope
        and (inspection.get("answers") is not None
             or inspection.get("recorded_at"))
    )
    status = (
        "완료",
        "완료" if financial_done and company_done else (
            "일부 완료" if financial_done or company_done else "대기"
        ),
        "기록 있음" if inspection_done else "대기",
        "확인 필요",  # A displayed or edited report is not a completed download.
    )
    return {
        "ready": True, "financial": financial_done,
        "company": company_done, "inspection": inspection_done,
        "statuses": status,
    }


def render_workflow_progress(state, page_title):
    """Render one row (two rows on narrow phones), avoiding long status panels."""
    current = {
        "기업자료 업로드": 0, "저장된 기업 조회": 0, "분석 결과": 1,
        "현장실사": 2, "보고서": 3,
    }.get(page_title, 0)
    result = workflow_state(state)
    statuses = result["statuses"]
    completed = sum((
        statuses[0] == "완료",
        statuses[1] == "완료",
        statuses[2] == "기록 있음",
    ))
    st.markdown(
        '<section class="workflow-progress" aria-label="기업진단 진행 현황">'
        '<div class="workflow-progress-top"><strong>진행 현황</strong>'
        f'<span>진행 기록 {completed}/3 · 보고서 완료는 다운로드 후 확인</span></div>'
        '<div class="workflow-progress-grid">'
        + "".join(
            '<div class="workflow-progress-item' +
            (" workflow-current" if idx == current else "") +
            (" workflow-done" if (idx == 0 and statuses[idx] == "완료")
             or (idx == 1 and statuses[idx] == "완료")
             or (idx == 2 and statuses[idx] == "기록 있음") else "") +
            '"><span class="workflow-progress-name">' +
            escape(label) + '</span><span class="workflow-progress-state">' +
            escape(statuses[idx]) + '</span></div>'
            for idx, (_, label, _) in enumerate(STEPS)
        ) + '</div></section>',
        unsafe_allow_html=True,
    )
    if not result["ready"]:
        st.caption("먼저 기업자료를 준비하면 단계별 진행 상태가 표시됩니다.")
    elif statuses[1] == "일부 완료":
        st.caption("분석 일부 완료 · 재무분석과 Gemini 기업분석을 모두 확인해 주세요.")
