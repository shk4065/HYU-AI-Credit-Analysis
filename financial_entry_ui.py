"""PDF-autofilled, reviewer-confirmed financial input for B team's analyzer.

Autofill only prepares a provisional draft. It never writes to Supabase,
and calculates ratios only after the user explicitly submits the form.
"""
from datetime import date
import hashlib
import json
import re

import streamlit as st

FINANCIAL_UI_VERSION = "2026-12-10-basis-scope-v9"
from analysis_modules.financial_autofill import extract_financial_draft
from analysis_modules.financial_integration import (
    METRIC_FIELDS,
    UNITS,
    build_financial_payload,
    run_confirmed_financial_analysis,
)
from analysis_modules.amount_display import compact_amount, exact_amount, format_input_number
from ui_responsive import render_financial_amounts
from analysis_modules.dart_review import fingerprint, payload_matches_dart


def _display_amount(record, key):
    value = record.get(key)
    return "" if value is None else format_input_number(value)


def _cached_pdf_draft(company_id, selected_file=None):
    company = st.session_state.get("company_data") or {}
    if str(company.get("company_id")) != str(company_id):
        return None
    documents = company.get("documents") or []
    if selected_file:
        documents = [
            document for document in documents
            if isinstance(document, dict)
            and document.get("file_name") == selected_file
        ]
    if not documents:
        return None
    fingerprint = hashlib.sha256()
    for document in documents:
        if not isinstance(document, dict):
            continue
        fingerprint.update(str(document.get("file_name") or "").encode("utf-8"))
        fingerprint.update(b"\0")
        fingerprint.update(str(document.get("text") or "").encode("utf-8"))
        fingerprint.update(b"\0")
        # The same PDF can have additional spatial coordinates computed on
        # a new upload; they must invalidate an earlier text-only draft.
        fingerprint.update(json.dumps(
            document.get("geometry_rows") or [], ensure_ascii=False,
            sort_keys=True, default=str,
        ).encode("utf-8"))
    digest = fingerprint.hexdigest()
    key = "b_fin_" + str(company_id) + "_pdf_draft"
    record = st.session_state.get(key, {})
    # Recompute drafts from the updated parser even when a Streamlit session
    # survives a code redeploy with identical PDF documents.
    extractor_version = 5
    if record.get("fingerprint") != digest or record.get("extractor_version") != extractor_version:
        record = {
            "fingerprint": digest,
            "extractor_version": extractor_version,
            "draft": extract_financial_draft(documents),
        }
        st.session_state[key] = record
    return record["draft"]


def _prefill_value(field, year_type, record, draft, use_autofill):
    if isinstance(record, dict) and record.get(field) is not None:
        return _display_amount(record, field)
    if use_autofill and draft:
        return format_input_number(draft.get("values", {}).get(field, {}).get(year_type, ""))
    return ""


def _reload_pdf_into_fields(scope, draft):
    """Explicit overwrite only; called from a button before form widgets render."""
    st.session_state[f"b_fin_{scope}_previous_year"] = draft["previous_year"]
    st.session_state[f"b_fin_{scope}_current_year"] = draft["current_year"]
    st.session_state[f"b_fin_{scope}_unit"] = draft["unit"]
    for field, _ in METRIC_FIELDS:
        values = draft.get("values", {}).get(field, {})
        st.session_state[f"b_fin_{scope}_prev_{field}"] = format_input_number(values.get("previous", ""))
        st.session_state[f"b_fin_{scope}_curr_{field}"] = format_input_number(values.get("current", ""))


def render_financial_entry(company_id, company_name):
    """Autofill review fields without modifying stored data or running AI."""
    if not company_id:
        st.info("먼저 기업자료를 등록하거나 저장된 기업을 선택해 주세요.")
        return

    scope = str(company_id)
    current_data = st.session_state.get("financial_data") or {}
    if str(current_data.get("company_id")) != scope:
        current_data = {}
    records = current_data.get("financials") or []
    records_by_year = {
        row.get("year"): row for row in records if isinstance(row, dict)
    }
    # Different PDFs may belong to different legal entities. Never combine
    # financial values from several companies into a single B report.
    company = st.session_state.get("company_data") or {}
    files = list(dict.fromkeys(
        str(d.get("file_name"))
        for d in company.get("documents", [])
        if isinstance(d, dict) and d.get("file_name")
    ))
    source_file = files[0] if len(files) == 1 else None
    if len(files) > 1:
        cleaned_name = re.sub(
            r"[^0-9a-z가-힣]", "",
            re.sub(r"주식회사|\\(주\\)|㈜", "", str(company_name), flags=re.I).lower()
        )
        matches = [
            file for file in files
            if cleaned_name and cleaned_name in re.sub(
                r"[^0-9a-z가-힣]", "", file.lower()
            )
        ]
        options = ["재무제표 PDF를 선택해 주세요"] + files
        source_file = st.selectbox(
            "재무분석 원본 PDF (서로 다른 기업의 재무 수치를 혼합하지 않습니다)",
            options, index=options.index(matches[0]) if len(matches) == 1 else 0,
            key=f"b_fin_{scope}_source_file",
        )
        if source_file == options[0]:
            source_file = None
        last_key = f"b_fin_{scope}_last_source"
        if last_key in st.session_state and st.session_state[last_key] != source_file:
            # Discard only unconfirmed form widgets, not saved calculations.
            for widget_key in list(st.session_state):
                if widget_key.startswith((f"b_fin_{scope}_prev_", f"b_fin_{scope}_curr_")):
                    st.session_state.pop(widget_key, None)
            for suffix in ("previous_year", "current_year", "unit"):
                st.session_state.pop(f"b_fin_{scope}_{suffix}", None)
        st.session_state[last_key] = source_file
    draft = _cached_pdf_draft(company_id, source_file) if source_file else None
    existing_result = st.session_state.get("financial_analysis_result") or {}
    today = date.today().year
    # Never silently overwrite a reviewer-confirmed result with a new PDF.
    use_autofill = bool(draft and draft.get("values") and not records and not existing_result)

    from dart_entry_ui import render_dart_import
    render_dart_import(scope, company_name, _reload_pdf_into_fields)

    # DART-first sessions should remain on the retrieved disclosure.
    # Do not render/focus the calculation form before the user explicitly
    # applies the retrieved values. PDF and manual workflows are unchanged.
    selected_dart = st.session_state.get(f"dart_verified_corp_{scope}") or {}
    pending_dart = st.session_state.get(f"dart_pending_corp_{scope}") or {}
    retrieved_dart = st.session_state.get(f"dart_draft_{scope}") or {}
    applied_dart = st.session_state.get(f"dart_applied_{scope}") or {}
    is_dart_first = bool(selected_dart and not source_file and not records and not existing_result)
    current_dart_draft = (
        retrieved_dart.get("draft") if
        retrieved_dart.get("corp_code") == selected_dart.get("corp_code")
        and retrieved_dart.get("year") == st.session_state.get(f"dart_year_{scope}")
        and retrieved_dart.get("basis") == ("OFS" if st.session_state.get(f"dart_basis_{scope}") == "별도(OFS)" else "CFS")
        else None
    )
    imported_current_dart = bool(
        isinstance(current_dart_draft, dict)
        and applied_dart.get("draft_fingerprint") == fingerprint(current_dart_draft)
    )
    if is_dart_first and not imported_current_dart:
        if current_dart_draft:
            st.info("DART 조회 결과를 먼저 확인해 주세요. 위의 '조회한 금액을 입력칸에 반영' 버튼을 누르면 재무비율 계산 입력칸이 열립니다.")
        else:
            st.info("먼저 위의 DART 재무정보를 조회해 주세요. 조회 결과를 확인한 뒤 계산으로 진행할 수 있습니다.")
        return

    if pending_dart and not selected_dart:
        st.info(
            "DART 기업개황 확인이 지연되고 있지만, 아래에서 공시 원문을 "
            "직접 확인한 2개년 금액을 입력하여 재무비율을 계산할 수 있습니다. "
            "PDF 업로드는 필수가 아닙니다."
        )
        st.caption("직접 입력은 공식 DART 자동 조회와 구별되며, 입력값의 출처·연도·금액은 이용자가 검증해야 합니다.")

    if st.session_state.pop(f"dart_apply_just_completed_{scope}", False):
        st.toast("✅ DART 조회 금액 반영 완료! 아래에서 재무비율을 계산하세요.", icon="✅")

    with st.expander("재무비율 계산 및 금액 확인", expanded=(imported_current_dart or not bool(existing_result))):
        if imported_current_dart:
            st.success("✅ DART 조회 금액을 입력칸에 반영했습니다. 아래 연도와 금액을 확인한 뒤 '재무비율 계산하기'를 눌러주세요.")
        if draft and draft.get("values"):
            st.success(
                f"PDF에서 재무 수치 {len(draft['values'])}개 항목의 전기·당기 후보를 자동 추출했습니다. "
                "**미검증 값**이므로 원본과 비교해 주세요."
            )
            st.caption(
                f"자동 탐색 기준: {draft['basis']}재무제표 · "
                f"{draft['previous_year']}년 / {draft['current_year']}년 · 단위 {draft['unit']}"
            )
            preview = []
            exact_preview = []
            for field, label in METRIC_FIELDS:
                values = draft["values"].get(field, {})
                source = draft.get("sources", {}).get(field, {})
                preview.append({
                    "항목": label,
                    "전기(보기 쉬운 금액)": compact_amount(values.get("previous"), draft["unit"]),
                    "당기(보기 쉬운 금액)": compact_amount(values.get("current"), draft["unit"]),
                    "근거 PDF": source.get("file", ""),
                    "페이지": source.get("page", ""),
                })
                exact_preview.append({
                    "항목": label,
                    f"전기 · {draft['unit']}": exact_amount(values.get("previous"), draft["unit"]),
                    f"당기 · {draft['unit']}": exact_amount(values.get("current"), draft["unit"]),
                })
            render_financial_amounts(
                preview, name=f"pdf_summary_{scope}",
                previous_key="전기(보기 쉬운 금액)",
                current_key="당기(보기 쉬운 금액)",
                details=("근거 PDF", "페이지"),
            )
            if st.checkbox("PDF 추출 원본 금액 보기 (쉼표 표시)", key=f"b_fin_{scope}_pdf_exact_amounts"):
                render_financial_amounts(
                    exact_preview, name=f"pdf_exact_{scope}",
                    previous_key=f"전기 · {draft['unit']}",
                    current_key=f"당기 · {draft['unit']}",
                )
            if existing_result or records:
                st.info(
                    "이미 확인·입력한 재무값이 있어 자동으로 덮어쓰지 않았습니다. "
                    "PDF 후보로 교체하려면 아래 버튼을 직접 눌러 주세요."
                )
            if st.button("PDF 추출값으로 입력칸 다시 채우기", key=f"b_fin_{scope}_reload_pdf"):
                st.session_state.pop(f"dart_applied_{scope}", None)
                st.session_state.pop(f"dart_confirmed_{scope}", None)
                _reload_pdf_into_fields(scope, draft)
                st.warning("입력칸을 미검증 PDF 값으로 교체했습니다. 기존 분석 결과는 자동 변경되지 않습니다. 원본 확인 후 다시 분석해 주세요.")
                st.rerun()
        elif draft:
            st.info("해당 PDF에서 자동 입력 가능한 2개년 재무 수치를 찾지 못했습니다. 아래에 원본 금액을 직접 입력할 수 있습니다.")
        else:
            st.info(
                "DART 조회 또는 PDF를 선택해 재무 수치를 가져오세요."
                if files else (
                    "DART에서 가져온 재무 수치를 위 입력창에 반영할 수 있습니다. "
                    "PDF 없이도 재무분석을 실행할 수 있습니다."
                    if st.session_state.get(f"dart_matches_{scope}")
                    else (
                        "현재 DART 기업개황 연결이 지연되고 있습니다. "
                        "직접 확인한 전기·당기 금액을 아래 입력칸에 수기로 입력할 수 있습니다. "
                        "PDF 업로드 없이 진행할 수 있습니다."
                        if pending_dart
                        else "DART 기업을 선택하거나 기업자료 업로드 화면에서 PDF를 등록해 주세요."
                    )
                )
            )

        if draft:
            for warning in draft.get("warnings", []):
                st.caption("확인 필요: " + warning)
            skipped = draft.get("skipped", {})
            if sum(skipped.values()):
                st.caption(
                    "자동 후보 제외: 기준 불명 " + str(skipped.get("unknown_basis", 0)) +
                    "건 · 연도 불명 " + str(skipped.get("unknown_year", 0)) +
                    "건 · 단위 불명 " + str(skipped.get("unknown_unit", 0)) + "건"
                )
            diagnostic = draft.get("diagnostic") or {}
            if st.checkbox("PDF 추출 상세 진단 보기", key=f"b_fin_{scope}_pdf_diagnostic"):
                st.write(
                    f"전달 문서: {diagnostic.get('documents', 0)}개 · "
                    f"텍스트 페이지: {diagnostic.get('nonempty_pages', 0)} / {diagnostic.get('pages', 0)}개"
                )
                st.write(
                    f"재무제표 키워드가 포함된 페이지: {diagnostic.get('keyword_pages', 0)}개 · "
                    f"정식 재무제표 제목 인식: {diagnostic.get('statement_pages', 0)}개"
                )
                st.write(
                    f"회계연도·기준·단위가 일치한 페이지: {diagnostic.get('eligible_pages', 0)}개 · "
                    f"금액 열 추출: {diagnostic.get('matched_rows', 0)}건"
                )
                st.write(
                    f"제목은 찾았지만 제외한 페이지: 연결/별도 불명 "
                    f"{skipped.get('unknown_basis', 0)}개, "
                    f"연도 불명 {skipped.get('unknown_year', 0)}개, "
                    f"단위 불명 {skipped.get('unknown_unit', 0)}개"
                )
                st.write(
                    f"재무 항목명 인식: {diagnostic.get('label_rows', 0)}건 · "
                    f"항목명 인식 후 금액 형식 읽기 실패: {diagnostic.get('unparsed_label_rows', 0)}건"
                )
                st.write(
                    f"실제 PDF 표 좌표 확인 페이지: {diagnostic.get('geometry_pages_checked', 0)}개 · "
                    f"좌표 기반 연도별 금액 후보: {diagnostic.get('geometry_rows', 0)}건"
                )
                st.write(
                    f"3개년 DART 재무제표에서 최신 2개년 추출: "
                    f"{diagnostic.get('dart_three_year_rows', 0)}건"
                )
                if diagnostic.get("geometry_pages_checked", 0) == 0:
                    st.info(
                        "현재 등록된 문서는 PDF의 행·열 좌표 데이터가 없습니다. "
                        "① 기업자료 업로드에서 원본 PDF를 다시 올려 기업자료를 "
                        "준비하면 좌표 기반 추출도 진행됩니다."
                    )
                by_field = diagnostic.get("labels_by_field") or {}
                st.caption(
                    "항목별 인식: " + ", ".join(
                        f"{label} {by_field.get(field, 0)}건"
                        for field, label in METRIC_FIELDS
                    )
                )
                if (diagnostic.get("eligible_pages", 0) > 0
                        and diagnostic.get("label_rows", 0) == 0):
                    st.warning(
                        "연도·단위까지 확인했으나 주요 재무 항목명을 인식하지 못했습니다. "
                        "해당 PDF의 표 항목명이 여러 열이나 글자 단위로 분리됐을 수 있습니다."
                    )
                elif (diagnostic.get("label_rows", 0) > 0
                      and diagnostic.get("matched_rows", 0) == 0):
                    st.warning(
                        "재무 항목명은 찾았으나 두 회계연도의 금액 열을 읽지 못했습니다. "
                        "주석 열·숫자 줄바꿈 등 PDF 표 배치를 더 확인해야 합니다."
                    )
                st.caption(
                    "재무제표 키워드 페이지가 0개면 업로드 자료가 재무제표 본문을 포함하는지 확인해 주세요. "
                    "키워드 페이지는 있지만 제목 인식이 0개라면 해당 PDF 표 레이아웃을 "
                    "추가 지원해야 할 수 있습니다. 보안상 원문과 재무 금액은 진단에 표시하지 않습니다."
                )

        st.caption(
            "원본 재무제표에서 전기·당기, 연결/별도 기준, 단위와 금액을 반드시 확인하세요. "
            "빈칸은 0원이 아닌 미확인 값으로 처리합니다."
        )
        st.caption("자동 입력 금액은 참고용입니다. 원본 확인 후 분석을 실행해 주세요.")

        start_previous = records[0].get("year", today - 2) if len(records) >= 2 else today - 2
        start_current = records[1].get("year", today - 1) if len(records) >= 2 else today - 1
        if use_autofill:
            start_previous = draft["previous_year"]
            start_current = draft["current_year"]
        default_unit = current_data.get("unit", "천원")
        if use_autofill:
            default_unit = draft["unit"]
        if default_unit not in UNITS:
            default_unit = "천원"

        show_amount_hints = st.checkbox(
            "입력 금액을 억·조 원으로 함께 보기",
            value=False, key=f"b_fin_{scope}_show_amount_hints",
            help="체크하면 입력값 아래에 한글 단위 금액을 표시합니다. 계산에는 원래 금액을 사용합니다.",
        )
        with st.container(key="mobile_financial_form"):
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
                for field, label in METRIC_FIELDS:
                    col_prev, col_curr = st.columns(2)
                    with col_prev:
                        previous_values[field] = st.text_input(
                            f"전기 {label}",
                            value=_prefill_value(field, "previous", previous, draft, use_autofill),
                            placeholder="예: 162,349,945,455", key=f"b_fin_{scope}_prev_{field}",
                        )
                        if show_amount_hints and str(previous_values[field]).strip():
                            st.caption("금액 규모: " + compact_amount(previous_values[field], unit))
                    with col_curr:
                        current_values[field] = st.text_input(
                            f"당기 {label}",
                            value=_prefill_value(field, "current", current, draft, use_autofill),
                            placeholder="예: 162,349,945,455", key=f"b_fin_{scope}_curr_{field}",
                        )
                        if show_amount_hints and str(current_values[field]).strip():
                            st.caption("금액 규모: " + compact_amount(current_values[field], unit))
                submitted = st.form_submit_button(
                    "재무비율 계산하기 →", type="primary", use_container_width=True,
                )

        if submitted:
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

            st.session_state["financial_data"] = payload
            st.session_state["financial_analysis_result"] = result
            # A completed B calculation is not independent verification of the
            # original filing. Track exact DART import/input matches for
            # provenance; public-facing UI must not claim manual verification.
            st.session_state.pop(f"dart_confirmed_{scope}", None)
            applied = st.session_state.get(f"dart_applied_{scope}") or {}
            applied_draft = applied.get("draft")
            if (isinstance(applied_draft, dict)
                    and payload_matches_dart(payload, applied_draft)
                    and applied.get("draft_fingerprint") == fingerprint(applied_draft)):
                st.session_state[f"dart_confirmed_{scope}"] = {
                    "draft_fingerprint": fingerprint(applied_draft),
                    "b_fingerprint": fingerprint(result),
                }
            # The analyzer above rejects failed/empty results. Move only this
            # company to step 2; loading a saved result does not move the page.
            st.session_state[f"analysis_stage_sequential_{scope}"] = "company"
            st.rerun()
