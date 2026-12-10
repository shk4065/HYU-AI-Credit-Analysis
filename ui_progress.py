"""Compact, read-only workflow status summary for all Streamlit pages.

The chip status is an orientation hint, not proof of external verification.
It never loads private data, modifies an analysis, or persists to Supabase.
"""
from html import escape
import hashlib
import json

import streamlit as st

PROGRESS_UI_VERSION = "2026-12-10-chevron-v5"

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
            "ready": False, "company_name": "", "financial": False, "company": False,
            "inspection": False, "statuses": ("대기", "대기", "대기", "대기"),
        }

    fin = _for_company(state, "financial_analysis_result", scope)
    c_result = _for_company(state, "company_analysis_result", scope)
    inspection = _for_company(state, "inspection_results", scope)
    financial_done = bool(fin and fin.get("status", "success") != "error")
    limited_ready = bool(c_result.get("outage_limited") and c_result.get("status") == "success"
                         and c_result.get("company_scope") == scope)
    company_done = bool(
        c_result and c_result.get("status", "success") != "error"
        and c_result.get("analysis_mode") in ("gemini", "openai", "groq")
    )
    inspection_done = bool(
        inspection and str(inspection.get("company_scope") or "") == scope
        and (inspection.get("answers") is not None
             or inspection.get("recorded_at"))
    )
    status = (
        "완료",
        "완료" if financial_done and company_done else (
            "일부 완료" if financial_done or company_done or limited_ready else "대기"
        ),
        "기록 있음" if inspection_done else "대기",
        "확인 필요",  # A displayed or edited report is not a completed download.
    )
    return {
        "ready": True, "company_name": str(info["company_name"]).strip(), "financial": financial_done,
        "company": company_done, "limited_ready": limited_ready, "inspection": inspection_done,
        "statuses": status,
    }


def analysis_substep(state, result):
    """Read current, company-scoped UI milestones; no external calls or writes."""
    if not result["ready"]:
        return 1, "기업 선택", "기업자료를 준비해 주세요."
    scope = str(state.get("company_id") or (state.get("company_data") or {}).get("company_id") or "")
    fin = _for_company(state, "financial_analysis_result", scope)
    c_result = _for_company(state, "company_analysis_result", scope)
    verified = state.get(f"dart_verified_corp_{scope}") or {}
    draft = state.get(f"dart_draft_{scope}") or {}
    applied = state.get(f"dart_applied_{scope}") or {}
    benchmark = state.get(f"bok_auto_sector_{scope}") or {}
    stage = state.get(f"analysis_stage_sequential_{scope}", "finance")
    indicators = fin.get("indicators")
    fin_ready = bool(fin.get("status") == "success" and isinstance(indicators, dict)
                     and any(value is not None for value in indicators.values()))
    if not fin_ready:
        if verified.get("corp_code") and not applied.get("draft_fingerprint"):
            if draft.get("corp_code") == verified.get("corp_code") and draft.get("draft"):
                return 2, "재무정보 확인·반영", "다음: 재무비율 계산"
            return 2, "DART 재무정보 조회", "다음: 조회 금액 확인·반영"
        return 3 if applied.get("draft_fingerprint") else 2, "재무비율 계산" if applied.get("draft_fingerprint") else "재무정보 입력·확인", "다음: " + ("업종 평균 비교" if applied.get("draft_fingerprint") else "재무비율 계산")
    note = "업종 평균 비교: 확인 완료" if benchmark.get("status") == "success" else "업종 평균: 별도 확인 가능"
    if stage != "company":
        return 4, "재무비율·업종 평균 확인", "다음: 기업분석"
    # The analysis page records the actual source validation and cache match.
    # Fingerprint prevents a new financial result from reusing an old milestone.
    context = state.get(f"workflow_c_progress_{scope}") or {}
    fin_hash = hashlib.sha256(json.dumps(fin, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()
    if context.get("financial_hash") == fin_hash:
        if context.get("complete") and c_result.get("status") == "success" and c_result.get("analysis_mode") in ("gemini", "openai", "groq") and not state.get(f"c_force_analysis_{scope}"):
            return 7, "AI 기업분석 완료", "다음: 현장실사"
        if result.get("limited_ready"):
            return 7, "제한 분석 · AI 미완료", "다음: 현장실사"
        if context.get("source_ready"):
            return 7, "AI 기업분석 실행", "다음: 현장실사"
    choice = state.get(f"c_dart_source_choice_v2_{scope}", "")
    if choice in ("업로드 PDF", "재무정보만") or not verified.get("corp_code"):
        return 5, "기업분석 자료 선택·확인", "다음: AI 기업분석 실행"
    filings = state.get(f"c_dart_filings_{scope}") or {}
    if filings.get("corp_code") == verified.get("corp_code") and filings.get("filings"):
        return 6, "사업내용 가져오기", "AI 기업분석 실행으로 자동 진행"
    return 5, "사업보고서 목록 조회", "AI 기업분석 실행으로 자동 진행 · " + note


STAGE_ROUTES = (
    "app_pages/upload.py", "app_pages/analysis.py",
    "app_pages/inspection.py", "app_pages/report.py",
)


def stage_link_enabled(index, current, result):
    """Permit revisiting stages and entering the next ready stage."""
    if index == 0 or index == current:
        return True
    if not result["ready"]:
        return False
    if index < current or index == 1:
        return True
    if index == 2:
        return bool(result["financial"] and (result["company"] or result.get("limited_ready")))
    return bool(result["inspection"])


def stage_visual_state(index, current, status):
    """Status colors reflect completion, not just the page being viewed."""
    if status in ("완료", "기록 있음"):
        return "done"
    return "active" if index == current else "pending"


def render_workflow_progress(state, page_title, target=None):
    """Render a single compact chevron strip with native page navigation."""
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
    detail = ""
    if current == 1:
        index, label, next_label = analysis_substep(state, result)
        current_label = f"세부 {index}/7 · {label}"
        detail = ('<div class="workflow-detail" role="status"><strong title="' + escape(current_label)
                  + '">' + escape(current_label) + '</strong><span title="' + escape(next_label)
                  + '">' + escape(next_label) + '</span></div>')
    company_name = result.get("company_name") or "미선택"
    company_line = ('<div class="workflow-company"><span>분석 기업</span><strong>'
                    + escape(company_name) + '</strong></div>')
    if target is not None:
        # A permanent placeholder for each element prevents transient overlap
        # when the before/after-page status refresh updates the sticky banner.
        stage_classes = " ".join(
            f"workflow-step-{i}-{stage_visual_state(i, current, status)}"
            for i, status in enumerate(statuses)
        )
        target["heading"].markdown(
            '<section class="workflow-progress workflow-nav-heading ' + stage_classes + '" aria-label="기업진단 진행 현황">'
            '<div class="workflow-progress-top"><strong>진행 현황</strong>'
            f'<span>진행 기록 {completed}/3</span></div>'
            + company_line + '</section>',
            unsafe_allow_html=True,
        )
        short_labels = ("기업자료", "재무·기업", "현장실사", "보고서")
        for idx, (_, label, _) in enumerate(STEPS):
            status = "진행 중" if statuses[idx] == "대기" and idx == current else statuses[idx]
            if idx == 3 and not result["inspection"] and idx != current:
                status = "대기"
            enabled = stage_link_enabled(idx, current, result)
            # The chevron color carries status; keep labels short on phones.
            label_text = short_labels[idx]
            target["links"][idx].page_link(
                STAGE_ROUTES[idx],
                label=label_text,
                use_container_width=True,
                disabled=not enabled,
                help=f"{status} · " + ("이 단계로 이동" if enabled else "앞 단계를 먼저 완료해 주세요."),
            )
        if detail:
            target["detail"].markdown(
                '<section class="workflow-progress workflow-nav-detail">' + detail + '</section>',
                unsafe_allow_html=True,
            )
        else:
            target["detail"].empty()
        return
    render = st
    render.markdown(
        '<section class="workflow-progress" aria-label="기업진단 진행 현황">'
        '<div class="workflow-progress-top"><strong>진행 현황</strong>'
        f'<span>진행 기록 {completed}/3 · 보고서 완료는 다운로드 후 확인</span></div>'
        + company_line + '<div class="workflow-progress-grid">'
        + "".join(
            '<div class="workflow-progress-item' +
            (" workflow-current" if idx == current else "") +
            (" workflow-done" if (idx == 0 and statuses[idx] == "완료")
             or (idx == 1 and statuses[idx] == "완료")
             or (idx == 2 and statuses[idx] == "기록 있음") else "") +
            '"><span class="workflow-progress-name">' +
            escape(label) + '</span><span class="workflow-progress-state">' +
            escape(('진행 중' if statuses[idx] == '대기' and idx == current else statuses[idx])) + '</span></div>'
            for idx, (_, label, _) in enumerate(STEPS)
        ) + '</div>' + detail + '</section>',
        unsafe_allow_html=True,
    )
