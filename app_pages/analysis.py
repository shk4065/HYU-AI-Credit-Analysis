import os
import hashlib
import json
import streamlit as st
from step_navigation import render_next_step
from supabase_client import get_supabase_client
from analysis_modules.c_review import ASSESSMENT_CRITERIA, is_rubric_caution_echo
from analysis_modules.company_source import document_names, company_source_text, source_fingerprint
# Streamlit pulls GitHub updates without always restarting its Python process.
# Explicitly refresh these pure modules to avoid using stale imported functions.
import importlib
import analysis_modules.company_analysis as company_analysis
if getattr(company_analysis, "COMPANY_AI_VERSION", None) != "2026-12-10-groq-free-v1":
    company_analysis = importlib.reload(company_analysis)
run_company_analysis = company_analysis.run_company_analysis
import analysis_modules.financial_autofill as financial_autofill
import financial_entry_ui
# Reload only on a version mismatch. Reloading on every Streamlit widget
# rerun could interfere with concurrent app sessions.
if getattr(financial_entry_ui, "FINANCIAL_UI_VERSION", None) != "2026-12-10-demo-handoff-v8":
    importlib.reload(financial_autofill)
    importlib.reload(financial_entry_ui)
    # Refresh the DART results renderer after live deployment too.
    import dart_entry_ui
    importlib.reload(dart_entry_ui)

import dart_entry_ui
if getattr(dart_entry_ui, "GUEST_DART_UI_VERSION", None) != "2026-12-10-listed-alias-v2":
    importlib.reload(dart_entry_ui)

from html import escape


def _analysis_card(kind, title, items):
    """Render visible, escaped warnings without changing stored AI analysis."""
    if kind not in ("risk", "check"):
        raise ValueError("Unknown analysis card type")
    safe_items = []
    for item in items or []:
        if isinstance(item, dict):
            label = str(item.get("item") or item.get("title") or "확인 항목").strip()
            detail = str(item.get("result") or item.get("reason") or "").strip()
            evidence = str(item.get("reason") or "").strip()
            if evidence == detail:
                evidence = ""
            line = "<strong>" + escape(label) + "</strong>"
            if detail:
                line += " — " + escape(detail)
            if evidence:
                line += '<div class="analysis-card-detail">' + escape(evidence) + "</div>"
        else:
            line = escape(str(item or "").strip())
        if line:
            safe_items.append('<li class="analysis-card-item">' + line + "</li>")
    if not safe_items:
        return False
    icon = "⚠️" if kind == "risk" else "🔎"
    st.markdown(
        '<section class="analysis-notice-card analysis-' + kind + '" role="note">'
        '<div class="analysis-card-title">' + icon + " " + escape(title) + "</div>"
        '<ul class="analysis-card-list">' + "".join(safe_items) + "</ul></section>",
        unsafe_allow_html=True,
    )
    return True


def _analysis_muted(text):
    st.markdown(
        '<p class="analysis-muted-note">' + escape(str(text)) + "</p>",
        unsafe_allow_html=True,
    )


st.markdown("""
<style>
/* Smaller secondary labels, but leave metric values and actions legible. */
div[data-testid="stCaptionContainer"] p {
    font-size: .82rem !important;
    line-height: 1.45 !important;
}
.analysis-muted-note {
    font-size: .82rem;
    color: #667085;
    line-height: 1.5;
    margin: .3rem 0 .75rem;
}
.analysis-notice-card {
    border: 1.5px solid;
    border-radius: 12px;
    padding: 14px 16px;
    margin: 10px 0 16px;
}
.analysis-risk {
    border-color: #dc3545;
    background: #fff5f5;
    color: #732327;
}
.analysis-check {
    border-color: #e5a140;
    background: #fff9ed;
    color: #794b14;
}
.analysis-card-title {
    font-size: 1rem;
    font-weight: 700;
    margin-bottom: .45rem;
}
.analysis-card-list {
    margin: 0;
    padding-left: 1.25rem;
}
.analysis-card-item {
    padding: .12rem 0;
    line-height: 1.55;
    font-size: .95rem;
    overflow-wrap: anywhere;
}
.analysis-card-detail {
    color: #56606a;
    font-size: .83rem;
    padding-top: .25rem;
}
@media (max-width: 768px) {
    .analysis-muted-note,
    div[data-testid="stCaptionContainer"] p { font-size: .78rem !important; }
    .analysis-notice-card { padding: 12px 14px; margin: 8px 0 14px; }
    .analysis-card-item { font-size: .91rem; }
}
@media (prefers-color-scheme: dark) {
    .analysis-risk { background: #3c2024; border-color: #e67983; color: #ffe2e5; }
    .analysis-check { background: #3b2d16; border-color: #e4af60; color: #ffebc7; }
    .analysis-card-detail { color: #d7dce1; }
    .analysis-muted-note { color: #aeb7c2; }
}
</style>
""", unsafe_allow_html=True)

def _gemini_settings():
    """Streamlit Secrets를 우선 사용해 현재 설정을 일관되게 적용합니다."""
    key = str(st.secrets.get("GEMINI_API_KEY", "") or os.getenv("GEMINI_API_KEY", "")).strip()
    model = str(st.secrets.get("GEMINI_MODEL", "") or os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")).strip()
    return key, model or "gemini-2.5-flash-lite"

def _gemini_diagnostic_error(exc):
    """오류 내용을 API 키나 요청 데이터 없이 안전하게 요약합니다."""
    status = getattr(exc, "status_code", None)
    code = str(status) if status is not None else "확인 불가"
    if status == 429:
        reason = "요청이 제한되었습니다. 프로젝트의 모델별 RPM/TPM/RPD 및 일시적 제한을 확인해 주세요."
    elif status == 404:
        reason = "해당 API 경로에서 요청 모델을 찾을 수 없습니다. 아래 모델 목록을 확인해 주세요."
    elif status in (401, 403):
        reason = "API 키 또는 프로젝트의 모델 접근 권한을 확인해 주세요."
    elif status == 503:
        reason = "Gemini 서비스가 일시적으로 응답하지 않습니다."
    else:
        reason = "서버 로그에서 오류를 확인해 주세요."
    detail = ""
    try:
        response = getattr(exc, "response", None)
        payload = response.json() if response is not None else {}
        error = payload.get("error", {}) if isinstance(payload, dict) else {}
        message = error.get("message", "") if isinstance(error, dict) else ""
        if isinstance(message, str):
            # 외부 API의 메시지에 키가 포함되는 예외 상황까지 대비합니다.
            secret, _ = _gemini_settings()
            detail = message.replace(secret, "[REDACTED]")[:700] if secret else message[:700]
    except Exception:
        pass
    return f"{type(exc).__name__} (HTTP {code}): {reason}" + (f" 상세 사유: {detail}" if detail else "")


st.title("② 분석 결과")
if st.session_state.get("access_mode") == "guest":
    st.caption("비로그인 체험 · 결과는 현재 접속 중에만 유지됩니다.")
st.caption("재무·사업 분석을 확인하고 현장실사 질문을 준비하세요.")

is_guest = st.session_state.get("access_mode") == "guest"
supabase = None if is_guest else get_supabase_client()
company_data = st.session_state.get("company_data", {})
financial_data = st.session_state.get("financial_data", {})
company_info = company_data.get("company_info", {})
company_id = st.session_state.get("company_id", company_data.get("company_id"))

financial_result = st.session_state.get("financial_analysis_result", {})
company_result = st.session_state.get("company_analysis_result", {})

# Supabase에서 최신 분석 결과 불러오기
if company_id and not is_guest:
    try:
        if not financial_result:
            response = (supabase.table("financial_analyses")
                .select("analysis_data").eq("company_id", company_id)
                .order("created_at", desc=True).limit(1).execute())
            if response.data:
                financial_result = response.data[0]["analysis_data"]
                st.session_state["financial_analysis_result"] = financial_result

        if not company_result:
            response = (supabase.table("company_analyses")
                .select("analysis_data").eq("company_id", company_id)
                .order("created_at", desc=True).limit(1).execute())
            if response.data:
                company_result = response.data[0]["analysis_data"]
                st.session_state["company_analysis_result"] = company_result
    except Exception as e:
        st.error("저장된 분석 결과를 불러오지 못했습니다.")
        st.exception(e)

# The original DART guest starter only stored the corporation's name.
# Enrich old and new guest sessions once, from official public API responses.
# The corporation identity must match the exact selection in this session.
from datetime import date
from analysis_modules.dart_company_profile import (
    normalized_corp_name, fetch_company_basics, merge_missing_company_fields,
)
dart_verified = st.session_state.get(f"dart_verified_corp_{company_id}")
dart_basics_scope = bool(
    is_guest and str(company_id or "").startswith("guest-")
    and isinstance(dart_verified, dict)
    and normalized_corp_name(dart_verified.get("corp_name"))
    == normalized_corp_name(company_info.get("company_name"))
    and normalized_corp_name(company_info.get("company_name"))
)
target_years = financial_result.get("financial_years") or [] if isinstance(financial_result, dict) else []
dart_profile_year = (
    int(target_years[-1])
    if len(target_years) >= 2 and financial_result.get("company_scope") == str(company_id)
    else date.today().year - 1
)
dart_profile_year = min(max(dart_profile_year, 2015), date.today().year)
dart_basics_key = f"dart_basics_fetched_{company_id}"
dart_profile_missing = any(
    not str(company_info.get(field) or "").strip()
    for field in ("industry", "establishment_date", "employee_count")
)

def _load_current_dart_company_basics():
    try:
        key = str(st.secrets.get("DART_API_KEY", "") or "").strip()
        code = str(dart_verified.get("corp_code") or "")
        if not key:
            return False
        profile = fetch_company_basics(
            key, code, company_info["company_name"], dart_profile_year,
        )
        updated = merge_missing_company_fields(company_info, profile)
        company_data["company_info"] = updated
        st.session_state["company_data"] = company_data
        company_info.clear()
        company_info.update(updated)
        if profile.get("basic_source"):
            st.session_state[f"dart_overview_retrieved_at_{company_id}"] = date.today().isoformat()
        return True
    except (ValueError, TypeError, KeyError):
        return False

# The company is already verified on selection; missing optional metadata
# (especially employee_count) must not trigger an expensive DART call
# on every analysis page rerun. '기본정보 다시 조회' is an explicit action.
if dart_basics_scope and dart_profile_missing and not st.session_state.get(dart_basics_key):
    st.session_state[dart_basics_key] = True

if st.session_state.pop("guest_dart_just_selected", None) == company_id:
    st.success("기업 선택이 완료되었습니다. 이 화면에서 바로 재무·기업분석을 진행할 수 있습니다.")

st.write("**분석 기업:**", company_info.get("company_name") or "기업을 선택해 주세요")
with st.expander("기업 기본정보 보기", expanded=False):
    if not is_guest and company_id:
        st.page_link(
            "app_pages/companies.py",
            label="기업 기본정보만 수정하기 (PDF 재업로드 불필요)",
            icon="✏️",
        )
    if company_info:
        st.write("**업종:**", company_info.get("industry") or (
            "DART 공시에서 확인되지 않음" if dart_basics_scope else "미입력"
        ))
        st.write("**설립일:**", company_info.get("establishment_date") or (
            "DART 공시에서 확인되지 않음" if dart_basics_scope else "미입력"
        ))
        if dart_basics_scope:
            retrieved = st.session_state.get(f"dart_overview_retrieved_at_{company_id}")
            if company_info.get("basic_source"):
                st.caption(
                    "자료 출처: Open DART 기업개황(company.json)"
                    + (f" · 조회일: {retrieved}" if retrieved else " · 조회일 기록 없음")
                )
                st.caption("기업개황 API는 별도의 정보 기준일을 제공하지 않습니다. 최신 내용은 원 공시를 확인해 주세요.")
            else:
                st.caption("DART 기업개황을 조회했으나 기본정보를 확인하지 못했습니다.")
            st.caption("비로그인 체험 자료는 현재 세션에서만 유지되며 DB에는 저장되지 않습니다.")
            if st.button("기본정보 다시 조회", key=f"refresh_dart_basics_{company_id}"):
                if _load_current_dart_company_basics():
                    st.session_state[dart_basics_key] = True
                    st.rerun()
                else:
                    st.warning("기업 기본정보를 가져오지 못했습니다. 잠시 후 다시 시도해 주세요.")
    else:
        st.info("먼저 기업을 선택하거나 자료를 등록해 주세요.")

    if not is_guest and company_id and company_info.get("company_name"):
        st.divider()
        from dart_profile_refresh_ui import render_signed_in_dart_basics_refresh
        render_signed_in_dart_basics_refresh(
            company_id, company_data, company_info, supabase,
        )

st.divider()

# Sequential, company-scoped workflow. A completed B result is required
# before C's business-analysis controls are rendered.
analysis_stage_key = f"analysis_stage_sequential_{company_id}"
financial_complete = bool(
    isinstance(financial_result, dict)
    and financial_result.get("status") == "success"
    and isinstance(financial_result.get("indicators"), dict)
    and any(value is not None for value in financial_result["indicators"].values())
    and (
        not financial_result.get("company_scope")
        or str(financial_result.get("company_scope")) == str(company_id)
    )
)
if not financial_complete:
    st.session_state[analysis_stage_key] = "finance"
analysis_stage = st.session_state.get(analysis_stage_key, "finance")
if analysis_stage not in ("finance", "company"):
    analysis_stage = "finance"
st.caption("① 재무분석 → ② 기업분석 → ③ 현장실사 → ④ 보고서 출력")

if analysis_stage == "finance":
    # 재무 분석 결과 (B 담당)
    st.subheader("① 재무분석")
    st.caption("DART 재무정보를 확인하고 필요한 경우 재무비율을 계산하세요.")

    # Put the step transition BEFORE lengthy financial forms, comparison
    # widgets and network-backed output. It is only available after real B
    # ratios exist for the current selected company.
    if financial_complete:
        st.success("재무분석 완료 · 계산 결과가 준비됐습니다.")
        if st.button(
            "다음 단계: ② 기업분석 →",
            type="primary",
            key=f"financial_to_company_{company_id}",
            use_container_width=True,
        ):
            st.session_state[analysis_stage_key] = "company"
            st.rerun()
    financial_entry_ui.render_financial_entry(company_id, company_info.get("company_name", ""))
    if financial_complete:
        st.markdown("#### 📊 재무비율 분석 결과")
        st.caption("재무 비교 화면 v2026.12.10-sector-search · 공식 업종 자동 비교 및 검색 변경")
        # Ratios and verified BOK sector means are displayed together after B
        # completes, with no expander or separate fetch button.
        from inline_benchmark_ui import render_financial_metrics_with_sector
        render_financial_metrics_with_sector(financial_result, company_info, company_id)

        # Optional comparison uses only explicitly sourced, user-reviewed values.
        # It never implies a verified industry-wide average or writes to Supabase.
        from peer_financial_comparison import render_peer_comparison
        render_peer_comparison(financial_result, company_info, company_id)

        if financial_result.get("source") == "user_reviewed_financial_values":
            years = financial_result.get("financial_years", [])
            year_label = " / ".join(map(str, years))
            _analysis_muted(
                f"입력 출처: 담당자가 확인한 재무 수치 · 회계연도: {year_label} · "
                f"단위: {financial_result.get('unit', '미확인')} · 자동 추출값 확정 아님"
            )

        risks = financial_result.get("risk_factors", [])
        if not _analysis_card("risk", "재무 위험요인", risks):
            _analysis_muted("규칙 기반 위험 신호가 확인되지 않았습니다. 재무상태가 안전하다는 뜻은 아닙니다.")

        checks = financial_result.get("additional_checks", [])
        if not _analysis_card("check", "추가 확인사항", checks):
            _analysis_muted("추가 확인사항이 자동 생성되지 않았습니다.")

        if not is_guest:
            st.caption("저장 버튼을 누르면 현재 로그인 계정의 선택 기업에만 결과를 저장합니다. 기존 분석 행은 삭제하거나 수정하지 않습니다.")
        if st.button("재무분석 결과 Supabase에 저장", disabled=is_guest):
            if not company_id:
                st.warning("먼저 기업자료 업로드 화면에서 기업을 저장해 주세요.")
            else:
                try:
                    supabase.table("financial_analyses").insert({
                        "company_id": company_id, "analysis_data": financial_result
                    }).execute()
                    st.success("재무분석 결과가 저장되었습니다.")
                except Exception as e:
                    st.error("재무분석 결과 저장에 실패했습니다.")
                    st.exception(e)
    else:
        st.info("재무분석 결과가 없습니다. 재무 수치를 확인한 뒤 분석을 실행해 주세요.")

    st.divider()

# C opens after a successful B calculation or an explicit next-step action.
# Source retrieval and the Gemini call still require explicit consent.
if financial_complete and analysis_stage == "company":
    if st.button(
        "← 재무분석 결과 다시 보기",
        key=f"company_back_to_financial_{company_id}",
    ):
        st.session_state[analysis_stage_key] = "finance"
        st.rerun()
    # Keep the completed B ratios and official benchmark visible even after
    # financial_entry_ui automatically advances to C. Never re-run B or DART.
    st.markdown("#### 📊 재무비율 분석 결과")
    try:
        from inline_benchmark_ui import render_financial_metrics_with_sector
        render_financial_metrics_with_sector(financial_result, company_info, company_id)
    except Exception:
        # An optional comparison problem must not block C evidence retrieval.
        from analysis_modules.bok_industry_benchmark import DISPLAY_NAMES, numeric
        rows = []
        for code, label in DISPLAY_NAMES.items():
            value = numeric(financial_result["indicators"].get(code))
            rows.append({"지표": label, "분석기업": f"{value:.2f}%" if value is not None else "미확인"})
        st.table(rows)
        st.caption("업종 평균은 현재 표시하지 못했습니다. 기업분석은 계속할 수 있습니다.")
    st.divider()
    st.subheader("② 기업분석")
    st.caption("재무분석 완료 · AI 기업분석 실행 버튼을 누르세요.")

    documents = company_data.get("documents", [])
    source_names = document_names(documents)
    financial_pdf = st.session_state.get(f"b_fin_{company_id}_source_file")

    # Present the DART source BEFORE any PDF source selection.
    import dart_disclosure_ui
    # Community Cloud can update page code while imported modules stay loaded.
    if getattr(dart_disclosure_ui, "DISCLOSURE_UI_VERSION", None) != "2026-12-10-official-disclosure-v6":
        importlib.reload(dart_disclosure_ui)
    render_dart_primary_source = dart_disclosure_ui.render_dart_primary_source
    from analysis_modules.dart_financial_only_c import (
        financial_only_source, constrain_financial_only_result,
    )
    gemini_key, gemini_model = _gemini_settings()
    api_key_configured = bool(gemini_key)
    backup_key = str(st.secrets.get("GROQ_API_KEY", "") or "").strip()
    backup_model = str(st.secrets.get("GROQ_BACKUP_MODEL", "openai/gpt-oss-120b") or "openai/gpt-oss-120b").strip()
    allow_private_backup = False
    if backup_key:
        st.caption("공개 DART 원문·선택한 재무 수치는 Gemini 장애 시 예비 Groq API로 전송될 수 있습니다.")
        allow_private_backup = st.checkbox("업로드 문서도 예비 AI 사용에 동의합니다 (Groq 전송)", value=False, key=f"c_backup_consent_{company_id}")
    compact_renderer = getattr(dart_disclosure_ui, "render_compact_dart_source", None)
    if callable(compact_renderer):
        selected_evidence = compact_renderer(
            str(company_id), company_info.get("company_name", ""),
            financial_result, bool(source_names), company_result, api_key_configured,
        )
    else:
        selected_evidence = render_dart_primary_source(
            str(company_id), company_info.get("company_name", ""),
            financial_result, bool(source_names),
        )
    source_mode = selected_evidence.get("mode")
    financial_only_mode = False
    c_source_file = None
    source_text = ""

    if source_mode == "dart":
        dart_doc = selected_evidence.get("document") or {}
        source_text = str(dart_doc.get("source_text") or "")
        c_source_file = dart_doc.get("source_name") if source_text else None
    elif source_mode == "pdf":
        if len(source_names) == 1:
            c_source_file = source_names[0]
        elif len(source_names) > 1:
            options = ["기업분석 원본 PDF를 선택해 주세요"] + source_names
            c_source_file = st.selectbox(
                "분석에 사용할 PDF",
                options,
                index=options.index(financial_pdf) if financial_pdf in options else 0,
                key=f"c_analysis_source_{company_id}",
            )
            if c_source_file == options[0]:
                c_source_file = None
        source_text = company_source_text(documents, c_source_file)
    else:
        # Financial-only is an explicit DART fallback for guest sessions only.
        # Do not weaken the C evidence requirement for signed-in users.
        limited_source = ""
        if is_guest and company_id:
            limited_source = financial_only_source(
                company_id, company_info.get("company_name", ""), financial_result
            )
        if limited_source:
            source_text = limited_source
            c_source_file = "DART 재무분석 제한 근거"
            financial_only_mode = True
            st.warning(
                "이 모드는 확인된 재무비율만 사용합니다. 사업내용 원문이 없으므로 "
                "제품·서비스·사업모델·기술력·시장·성장성은 확인되지 않음으로 표시됩니다."
            )

    source_hash = source_fingerprint(c_source_file, source_text) if source_text else None
    source_matches_b = not (
        source_mode == "pdf" and financial_result and financial_pdf
        and c_source_file and financial_pdf != c_source_file
    )
    if source_mode == "pdf" and len(source_names) > 1 and not c_source_file:
        st.warning("서로 다른 기업의 자료가 섞이지 않도록 기업분석 원본 PDF를 먼저 선택해 주세요.")
    if not source_matches_b:
        st.error(
            "기업분석 원본과 재무분석에 사용한 PDF가 다릅니다. "
            "동일한 기업의 자료인지 확인한 뒤 다시 선택해 주세요."
        )
    if c_source_file and source_mode == "pdf":
        st.caption(f"분석 원본: {c_source_file}")

    if not api_key_configured:
        st.warning("AI 분석 연결이 설정되지 않았습니다. 관리자에게 문의해 주세요.")

    # The C analysis is only refreshed when explicitly requested; reusing an old
    # C result does NOT incorporate B financial ratios entered later.
    financial_hash = hashlib.sha256(
        json.dumps(financial_result if isinstance(financial_result, dict) else {},
                   sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()
    previous_source_is_verified = bool(
        company_result and source_hash
        and company_result.get("source_text_fingerprint") == source_hash
        and company_result.get("source_document_name") == c_source_file
    )
    previous_financial_is_verified = bool(
        company_result and
        company_result.get("financial_context_fingerprint") == financial_hash
    )
    cached_result_current = previous_source_is_verified and previous_financial_is_verified

    # Keep rare settings hidden. An existing result is shown below without
    # another API call; users can explicitly opt into reanalysis.
    force_analysis = bool(
        company_result and st.session_state.get(f"c_force_analysis_{company_id}", False)
    )

    if company_result and not cached_result_current:
        st.warning("현재 표시된 결과는 이전 자료의 분석입니다. 새 자료로 분석하려면 아래 실행 버튼을 눌러 주세요.")

    can_run_c = bool(source_text.strip()) and source_matches_b
    progress_key = f"workflow_c_progress_{company_id}"
    st.session_state[progress_key] = {
        "financial_hash": financial_hash,
        "source_ready": can_run_c,
        "complete": bool(cached_result_current and not force_analysis
                         and company_result and company_result.get("analysis_mode") in ("gemini", "openai", "groq")),
    }
    if company_result and cached_result_current and not force_analysis:
        if company_result.get("outage_limited"):
            st.caption("② 원문 기반 제한 분석 · AI 분석 미완료")
        else:
            st.caption("② 기업분석 완료 · 아래 결과를 확인하세요")
    if not source_text.strip() and source_mode == "limited":
        st.caption("먼저 재무분석을 완료하면 AI 분석을 실행할 수 있습니다.")
    elif not source_text.strip() and source_mode == "dart":
        if not selected_evidence.get("compact"):
            st.caption("사업보고서 원문 준비 후 AI 분석을 실행할 수 있습니다.")
    elif not source_text.strip() and source_mode == "pdf":
        st.caption("PDF 자료를 준비한 뒤 분석을 실행해 주세요.")

    # The button is displayed only when a first analysis or an explicit new run
    # is needed; merely viewing a cached result is never an API call.
    needs_analysis = not company_result or force_analysis or not cached_result_current
    if company_result and company_result.get("outage_limited"):
        needs_analysis = True
    run_requested = bool(selected_evidence.get("run_requested"))
    if not selected_evidence.get("compact"):
        if needs_analysis and st.button(
            "② AI 기업분석 실행", type="primary", disabled=not can_run_c,
            use_container_width=True,
            help="사업보고서 원문 또는 업로드 문서가 준비돼야 실행할 수 있습니다." if not can_run_c else "준비한 원문으로 AI 기업분석을 실행합니다.",
        ):
            run_requested = True
    outage_key = f"c_outage_{company_id}"
    outage_identity = (str(company_id), source_hash, financial_hash)
    if needs_analysis and run_requested and can_run_c and api_key_configured:
        try:
            # Streamlit Secrets에 API 키가 설정된 경우에만 환경변수로 전달합니다.
            os.environ["GEMINI_API_KEY"] = gemini_key
            os.environ["GEMINI_MODEL"] = gemini_model
            # B 재무 결과를 실제 C API 입력에 전달합니다. 새 결과에서만
            # fingerprint를 기록하므로 예전 결과를 최신 수치 반영 결과로 오인하지 않습니다.
            with st.spinner(
                "AI가 사업보고서를 분석하고 있습니다. 서버 과부하 발생 시 자동 복구를 시도합니다. "
                "완료 안내가 표시될 때까지 잠시 기다려 주세요."
            ):
                result = run_company_analysis(
                    source_text,
                    financial_context=financial_result if isinstance(financial_result, dict) else None,
                    backup_key=backup_key if (source_mode == "dart" and not financial_only_mode and is_guest) or allow_private_backup else "",
                    backup_model=backup_model,
                )
            if financial_only_mode:
                result = constrain_financial_only_result(
                    result, company_info.get("company_name", ""), financial_result
                )
            if result.get("status") == "success":
                result["financial_context_fingerprint"] = financial_hash
                result["source_text_fingerprint"] = source_hash
                result["source_document_name"] = c_source_file
                if result.get("analysis_mode") in ("gemini", "openai", "groq"):
                    st.session_state["company_analysis_result"] = result
                    st.session_state.pop(outage_key, None)
                    company_result = result
                    # Return to view mode after an explicitly requested new run.
                    # The checkbox is rendered later in this rerun, so clearing
                    # it here does not mutate an already-instantiated widget.
                    st.session_state[f"c_force_analysis_{company_id}"] = False
                    st.session_state[progress_key]["complete"] = True
                    st.success("기업분석이 완료되었습니다.")
                    if result.get("analysis_mode") == "groq":
                        st.caption("Gemini 장애로 예비 Groq에서 분석을 완료했습니다.")
                    elif result.get("gemini_fallback_used"):
                        st.caption("기본 모델 과부하로 대체 Gemini 모델에서 분석을 완료했습니다.")
                else:
                    st.warning("Gemini 분석이 실행되지 않았습니다. 아래 오류를 확인해 주세요.")
                    for message in result.get("errors", []):
                        st.warning(message)
                    company_result = None
            else:
                if result.get("ai_service_unavailable"):
                    st.session_state[outage_key] = outage_identity
                    st.warning("AI 서비스가 일시적으로 응답하지 않습니다. 공시 원문과 재무 결과는 유지됩니다.")
                    with st.expander("AI 연결 오류 상세", expanded=False):
                        for message in result.get("errors", []):
                            st.caption(message)
                else:
                    st.error("AI 분석이 완료되지 않았습니다. 아래 오류를 확인한 뒤 다시 시도해 주세요.")
                    for message in result.get("errors", []):
                        st.warning(message)
                company_result = None
        except Exception as e:
            st.error("기업분석 실행 중 오류가 발생했습니다.")
            st.exception(e)


    # Explicit opt-in only. Do not replace a successful AI result or transfer
    # evidence to another company; no additional network call or database write.
    prior_result = st.session_state.get("company_analysis_result") or {}
    if (st.session_state.get(outage_key) == outage_identity and can_run_c
            and not financial_only_mode and company_id
            and not (prior_result.get("status") == "success" and prior_result.get("analysis_mode") in ("gemini", "openai", "groq"))
            and not prior_result.get("outage_limited")):
        st.info("AI 서버 장애 중에도 원문에서 확인할 문장과 현장실사 질문을 정리할 수 있습니다. 생성형 AI 분석은 아니며 별도 검증이 필요합니다.")
        if st.button("공시·문서 기반 제한 분석으로 계속", key=f"c_outage_continue_{company_id}",
                     use_container_width=True):
            limited = company_analysis.run_outage_limited_analysis(source_text)
            if limited.get("status") == "success":
                limited["company_scope"] = str(company_id)
                limited["company_name"] = company_info.get("company_name")
                limited["financial_context_fingerprint"] = financial_hash
                limited["source_text_fingerprint"] = source_hash
                limited["source_document_name"] = c_source_file
                st.session_state["company_analysis_result"] = limited
                company_result = limited
                st.session_state[f"c_force_analysis_{company_id}"] = False
                st.info("제한 분석을 준비했습니다. AI 분석은 미완료이며 현장실사·보고서 초안으로 계속할 수 있습니다.")
            else:
                st.warning("원문에서 제한 분석용 문장을 확보하지 못했습니다.")

    with st.expander("다시 분석·AI 설정", expanded=False):
        st.caption("서버 과부하 또는 응답 형식 오류 시 제한된 자동 복구를 수행합니다(한 번 실행 시 총 최대 3회 호출). 사용량이 늘어날 수 있습니다.")
        force_analysis = (
            st.checkbox(
                "기존 결과 다시 분석하기 (AI 사용량 발생)",
                value=False, key=f"c_force_analysis_{company_id}",
            )
            if company_result else False
        )
        if st.checkbox("AI 연결 진단 보기", value=False, key=f"c_show_diagnostics_{company_id}"):
            st.caption(f"AI 모델: {gemini_model}")
            st.caption("예비 Groq: " + ("설정됨" if backup_key else "미설정"))
            if backup_key and st.button("예비 AI 최소 호출 테스트", key=f"c_backup_probe_{company_id}"):
                try:
                    from analysis_modules.ai_backup import backup_completion
                    response = backup_completion(backup_key, backup_model, [{"role": "user", "content": "연결 성공이라고만 답하세요."}], max_tokens=256)
                    if not (response.choices[0].message.content or "").strip():
                        raise RuntimeError("빈 응답")
                    st.success("예비 Groq 연결 성공")
                except Exception as exc:
                    st.warning("예비 AI 연결 실패 (HTTP " + str(getattr(exc, "status_code", None) or "확인 불가") + ")")
            st.caption("API 키 값은 화면에 표시하지 않습니다. 모델 목록 조회는 기업 문서를 전송하지 않습니다.")
            if st.button("사용 가능한 Gemini 모델 조회", disabled=not api_key_configured):
                try:
                    from openai import OpenAI
                    client = OpenAI(api_key=gemini_key, base_url="https://generativelanguage.googleapis.com/v1beta/openai/", timeout=20, max_retries=0)
                    models = client.models.list()
                    names = sorted(str(item.id) for item in models.data if getattr(item, "id", None))
                    st.write(f"조회된 모델 수: {len(names)}")
                    st.write(f"현재 설정 모델: `{gemini_model}`")
                    if gemini_model in names or ("models/" + gemini_model) in names:
                        st.success("현재 모델이 API 모델 목록에 있습니다.")
                    else:
                        st.warning("현재 설정 모델이 목록에서 확인되지 않았습니다.")
                    st.code("\n".join(names[:100]) if names else "모델 목록이 비어 있습니다.", language="text")
                except Exception as exc:
                    st.error(_gemini_diagnostic_error(exc))
            st.caption("아래 테스트는 짧은 메시지 한 번만 전송하며 API 요청 한도를 사용합니다.")
            if st.button("현재 모델 최소 호출 테스트", disabled=not api_key_configured):
                try:
                    from openai import OpenAI
                    client = OpenAI(api_key=gemini_key, base_url="https://generativelanguage.googleapis.com/v1beta/openai/", timeout=30, max_retries=0)
                    response = client.chat.completions.create(
                        model=gemini_model, messages=[{"role": "user", "content": "한국어로 연결 성공이라고만 답해주세요."}],
                        max_tokens=32,
                    )
                    st.success(f"Gemini 호출 성공 (모델: {response.model})")
                except Exception as exc:
                    st.error(_gemini_diagnostic_error(exc))
        

    # 결과 출력
    company_result = st.session_state.get("company_analysis_result", company_result)
    if company_result:
        if company_result.get("financial_only"):
            st.warning(company_result.get("financial_only_notice", "재무정보 기반 제한 분석으로 사업내용 평가 불가"))
        
        if company_result.get("outage_limited"):
            st.warning("AI 장애 대체 모드 · 원문 기반 제한 분석이며 생성형 AI 분석 결과가 아닙니다.")
        elif company_result.get("analysis_mode") in ("gemini", "openai", "groq"):
            st.caption("AI 기업분석 결과 · 공시·문서 내용의 사실확인이 필요합니다.")
            if company_result.get("analysis_mode") in ("openai", "groq"):
                st.caption("분석 모델: " + ("Groq " if company_result.get("analysis_mode") == "groq" else "OpenAI ") + str(company_result.get("ai_model") or ""))
                if company_result.get("ai_reduced_source"):
                    st.warning("장애 복구용 원문 발췌본으로 분석했습니다. 전체 공시를 별도 확인하세요.")
            if company_result.get("gemini_model_used"):
                st.caption("분석 모델: " + str(company_result["gemini_model_used"]))
            if company_result.get("gemini_reduced_source"):
                st.warning("서버 장애 복구용 핵심 원문 발췌본을 바탕으로 AI 분석했습니다. 전체 공시 검토를 대체하지 않으며 빠진 내용은 원문에서 확인해 주세요.")
        else:
            st.info("현재 결과는 키워드 기반 분석입니다. AI 해석 결과로 간주하지 마세요.")
        if company_result.get("errors"):
            for error in company_result["errors"]:
                st.warning(error)

        if company_result.get("test_data_notice"):
            st.info(company_result["test_data_notice"])

        # Present one concise summary per criterion. Supporting assessment details
        # and rubric definitions remain accessible without duplicating the overview.
        business_analysis = company_result.get("business_analysis") or {}
        details = company_result.get("assessment_details") or {}
        analysis_labels = {
            "products_services": "📦 제품·서비스",
            "business_model": "💼 사업모델",
            "technology": "⚙️ 기술 경쟁력",
            "market": "🎯 시장·경쟁환경",
            "growth_prospects": "📈 성장 가능성",
        }
        st.markdown("#### 기업 핵심 분석")
        st.caption("원문 키워드 기반 확인 후보입니다. 생성형 AI 요약이 아닙니다." if company_result.get("outage_limited") else "선택한 공시·문서에 기반한 AI 요약입니다. 최종 사실확인은 공시 원문을 확인해 주세요.")
        if company_result.get("financial_only"):
            st.info("재무자료만 있어 사업 관련 다섯 항목은 평가할 수 없습니다. 아래 위험 신호와 질문을 확인해 주세요.")
        else:
            for key, label in analysis_labels.items():
                overview = str(business_analysis.get(key) or "").strip()
                if not overview and isinstance(details, dict):
                    overview = str((details.get(key) or {}).get("strength") or "").strip()
                # A distinct, compact card per assessment makes long mobile
                # summaries scannable without hiding the evidence.
                with st.container(border=True):
                    st.markdown(f"**{label}**")
                    st.write(overview or "자료에서 확인되지 않음")
                    assessment = details.get(key) if isinstance(details, dict) else None
                    evidence = str((assessment or {}).get("evidence") or "").strip() if isinstance(assessment, dict) else ""
                    if evidence:
                        st.caption("제시된 자료 근거(AI 추출·독립 검증 전): " + evidence)
                    else:
                        st.caption("직접 인용된 근거 문구가 없어 원문 확인이 필요합니다.")

        # Expose sources and factual basis without pretending the AI has verified
        # their accuracy, and without introducing unsourced market-data estimates.
        confirmed = company_result.get("confirmed_facts") or []
        opinions = company_result.get("analysis_opinions") or []
        safe_facts = [fact for fact in confirmed if isinstance(fact, dict)]
        safe_opinions = [op for op in opinions if isinstance(op, dict)]
        st.markdown("#### 분석 근거와 정보 범위")
        st.caption("분석 자료: " + str(company_result.get("source_document_name") or c_source_file or "원본 문서명 미기록"))
        st.caption(
            f"자료 근거 후보 {len(safe_facts)}건 · "
            f"분석·추론 의견 {len(safe_opinions)}건 · "
            "정확성은 담당자가 원문과 별도 대조해야 합니다."
        )
        with st.expander("근거 문장·출처·추론의 근거 자세히 보기", expanded=False):
            st.caption("원문 페이지·문단 위치가 제공되지 않는 항목은 위치를 임의로 표시하지 않습니다. '확인된 사실'은 AI의 분류이며 공인 검증이 아닙니다.")
            if safe_facts:
                st.markdown("**자료에서 확인된 것으로 분류된 문장**")
                for i, fact in enumerate(safe_facts[:20], 1):
                    st.markdown(f"**{i}. {str(fact.get('claim') or '내용 미기록')}**")
                    st.write("근거 문구: " + str(fact.get("evidence") or "근거 문구 미기록"))
                    st.caption("출처 표기: " + str(fact.get("source") or company_result.get("source_document_name") or "출처 미기록"))
                if len(safe_facts) > 20:
                    st.caption(f"전체 {len(safe_facts)}건 중 앞의 20건만 표시합니다. 나머지는 저장된 원본 분석자료에서 확인해 주세요.")
            else:
                st.info("AI가 별도로 구조화한 사실·근거 문장이 없습니다. 분석 결과만으로 사실이 검증됐다고 판단하지 마세요.")
            if safe_opinions:
                st.markdown("**AI 해석·추론과 그 판단 근거**")
                for i, opinion in enumerate(safe_opinions[:15], 1):
                    st.markdown(f"**{i}. {str(opinion.get('item') or '분석 의견')}**")
                    st.write(str(opinion.get("opinion") or "의견 미기록"))
                    st.caption("판단 근거: " + str(opinion.get("basis") or "구체적 근거 미기록 · 검증 필요"))
                if len(safe_opinions) > 15:
                    st.caption(f"전체 {len(safe_opinions)}건 중 앞의 15건을 표시합니다.")
            else:
                st.caption("별도로 구조화한 AI 추론 의견이 없습니다.")
            st.warning("상용 기업분석 보고서에서 제공하는 신용평점, 외부 시장조사, 경쟁사 정량 비교, 실시간 뉴스 등의 자료는 이 화면에서 자동 검증·제공하지 않습니다.")

        risks = company_result.get("risk_factors") or []
        verifications = company_result.get("document_verifications") or []
        st.markdown("#### 위험요인 및 확인할 사항")
        if not _analysis_card("risk", "기업 사업 위험요인", risks):
            _analysis_muted("현재 분석에서 확인된 사업 위험 신호가 없습니다. 위험이 없다는 의미는 아닙니다.")
        if verifications:
            _analysis_card("check", "자료 검증·추가 확인사항", verifications)
            _analysis_muted("각 항목의 근거 및 요청자료는 아래 '상세 근거·요청자료'에서 확인할 수 있습니다.")

        questions = company_result.get("field_inspection_questions") or []
        st.markdown("#### 현장실사 확인 질문")
        if questions:
            for i, item in enumerate(questions, 1):
                if isinstance(item, dict):
                    question = str(item.get("question") or "").strip()
                else:
                    question = str(item).strip()
                for prefix in ("[AI 생성 질문]", "[재무 확인 질문]", "[규칙 기반 질문]", "[엑셀 원본 질문]"):
                    if question.startswith(prefix):
                        question = question[len(prefix):].strip()
                if question:
                    with st.container(border=True):
                        st.markdown(f"**질문 {i}**")
                        st.write(question)
        else:
            st.caption("생성된 질문이 없습니다. 추가 원문을 확인해 주세요.")

        with st.expander("상세 근거·보완요인·추가 요청자료", expanded=False):
            st.caption("아래 항목은 공시 내용에 대한 AI 해석과 확인 필요사항이며, 독립적인 검증 완료를 의미하지 않습니다.")
            if isinstance(details, dict) and details:
                st.markdown("**평가 항목별 근거**")
                for key, label in analysis_labels.items():
                    item = details.get(key)
                    if not isinstance(item, dict):
                        continue
                    st.markdown(f"**{label}**")
                    strength = str(item.get("strength") or "").strip()
                    if strength:
                        st.write("근거 기반 강점: " + strength)
                    caution = str(item.get("caution") or "").strip()
                    if caution and not is_rubric_caution_echo(key, caution):
                        st.write("보완·검증: " + caution)
                    elif caution:
                        st.caption("검증 예시(미확인): 일반 평가기준의 예시이며, 이 기업의 약점으로 확인된 사항은 아닙니다.")
                    if item.get("evidence"):
                        st.caption("공시·문서 근거: " + str(item["evidence"]))
            if risks:
                st.markdown("**위험요인 근거**")
                for item in risks:
                    if isinstance(item, dict) and item.get("evidence"):
                        st.write(f"• {item.get('item', '위험요인')}: {item['evidence']}")
            if verifications:
                st.markdown("**자료 검증사항**")
                for item in verifications:
                    if isinstance(item, dict):
                        st.write(f"• **{item.get('item') or '확인사항'}** — {item.get('reason') or '원문 확인 필요'}")
                        if item.get("evidence"):
                            st.caption("근거: " + str(item["evidence"]))
                    elif str(item).strip():
                        st.write("• " + str(item))
            documents_needed = company_result.get("additional_documents") or []
            if documents_needed:
                st.markdown("**추가 요청자료**")
                for item in documents_needed:
                    if str(item).strip():
                        st.write("• " + str(item))
            st.markdown("**평가 기준 안내**")
            for spec in ASSESSMENT_CRITERIA.values():
                st.caption(f"{spec['label']}: {spec['focus']}")
            st.caption("평가 기준은 기업의 확정된 강점·약점이 아닙니다.")

        if st.button("기업분석 결과 Supabase에 저장", disabled=is_guest or bool(company_result.get("outage_limited"))):
            if not company_id:
                st.warning("먼저 기업자료 업로드 화면에서 기업을 저장해 주세요.")
            else:
                try:
                    supabase.table("company_analyses").insert({
                        "company_id": company_id, "analysis_data": company_result
                    }).execute()
                    st.success("기업분석 결과가 저장되었습니다.")
                except Exception as e:
                    st.error("기업분석 결과 저장에 실패했습니다.")
                    st.exception(e)
    else:
        # The source picker and the single primary action above explain the next step.
        pass

    # A complete company analysis unlocks the inspection screen. The button is
    # an explicit navigation action; it does not trigger a new Gemini request.
    # Stale results remain clearly identified by the existing source warnings.
    if isinstance(company_result, dict) and company_result.get("status") == "success":
        render_next_step(
            "app_pages/inspection.py", label="현장실사 질문 확인", key="analysis_inspection",
        )

    st.divider()

    with st.expander("업로드한 기업자료 확인"):
        if documents:
            for document in documents:
                st.write(f"**파일명:** {document.get('file_name', '이름 없음')}")
                st.write(f"**문서 종류:** {document.get('document_type', 'unknown')}")
        else:
            st.write("저장된 문서가 없습니다.")
