"""A 담당: 기업별 현장실사 질문, 확인 상태, 답변 및 Supabase 저장."""
import hashlib
from datetime import datetime, timezone

import streamlit as st
from ui_design import notice_card, secondary_note

from supabase_client import get_supabase_client
from step_navigation import render_next_step


is_guest = st.session_state.get("access_mode") == "guest"
st.title("③ 현장실사 입력")
if is_guest:
    st.info("비로그인 체험: 현장실사 결과는 현재 세션에만 보관합니다.")
st.caption("기업분석에서 생성한 질문을 검토하고 현장 확인 결과를 기록합니다. 최종 사실 확인은 담당자가 수행합니다.")

company_data = st.session_state.get("company_data", {})
company_info = company_data.get("company_info", {})
company_id = st.session_state.get("company_id") or company_data.get("company_id")
company_name = company_info.get("company_name") or "기업명 미입력"

if not company_id:
    st.info("왼쪽 사이드바에서 저장된 기업을 먼저 선택해 주세요.")
    st.stop()

st.subheader(f"실사 대상 기업: {company_name}")
scope = str(company_id)
prefix = "inspection_" + hashlib.sha256(scope.encode("utf-8")).hexdigest()[:16]


def load_latest(table, column):
    if is_guest:
        return {}
    response = (
        get_supabase_client().table(table).select(column)
        .eq("company_id", company_id)
        .order("created_at", desc=True).limit(1).execute()
    )
    return (response.data[0].get(column) or {}) if response.data else {}


def question_id(question):
    return hashlib.sha256(question.encode("utf-8")).hexdigest()[:16]


def clear_form_values():
    for name in list(st.session_state):
        if name.startswith(prefix + "_"):
            del st.session_state[name]


company_result = st.session_state.get("company_analysis_result", {})
try:
    if not company_result:
        company_result = load_latest("company_analyses", "analysis_data")
        st.session_state["company_analysis_result"] = company_result
except Exception as exc:
    st.error(f"기업분석 결과 조회 실패: {type(exc).__name__}")
    st.stop()

raw_questions = company_result.get("question_details") or company_result.get("field_inspection_questions") or []
questions = []
seen = set()
for item in raw_questions:
    if isinstance(item, dict):
        q = str(item.get("question") or "").strip()
        category = str(item.get("category") or "").strip()
        purpose = str(item.get("purpose") or "").strip()
        risk = str(item.get("related_risk") or "").strip()
    else:
        q, category, purpose, risk = str(item).strip(), "", "", ""
    if q and q not in seen:
        questions.append({"question": q, "category": category, "purpose": purpose, "related_risk": risk})
        seen.add(q)

saved = st.session_state.get("inspection_results", {})
if not isinstance(saved, dict) or saved.get("company_scope") != scope:
    saved = {}
    st.session_state.pop("inspection_results", None)

if not saved:
    try:
        saved = load_latest("inspection_results", "inspection_data")
        if saved:
            saved["company_scope"] = scope
            st.session_state["inspection_results"] = saved
    except Exception as exc:
        st.warning(f"기존 현장실사 결과를 불러오지 못했습니다 ({type(exc).__name__}). Supabase 테이블과 접근 권한을 확인해 주세요.")

if st.button("DB에 저장된 최신 현장실사 결과 다시 불러오기", disabled=is_guest):
    try:
        latest = load_latest("inspection_results", "inspection_data")
        latest["company_scope"] = scope
        st.session_state["inspection_results"] = latest
        clear_form_values()
        st.rerun()
    except Exception as exc:
        st.error(f"재조회 실패: {type(exc).__name__}")

if not questions:
    st.warning("기업분석 질문이 없습니다. 기업분석 결과를 먼저 저장해 주세요. 예시 질문을 실제 실사 기록으로 저장하지 않습니다.")
    st.stop()

if company_result.get("analysis_mode") not in ("gemini", "openai", "groq"):
    st.warning("현재 질문은 생성형 AI 분석이 아닌 규칙 기반 결과일 수 있습니다. 원문 확인 후 사용하세요.")
else:
    st.caption(f"확인할 질문 {len(questions)}개")

saved_items = {
    x.get("question"): x for x in saved.get("answers", [])
    if isinstance(x, dict) and x.get("question")
}
status_options = ["미확인", "확인 완료", "추가 확인 필요", "해당 없음"]

st.divider()
st.subheader("현장실사 질문")
show_question_detail = st.checkbox(
    "질문의 분류·확인 목적 보기",
    value=False, key=f"{prefix}_question_meta",
)
with st.form(prefix + "_form"):
    entries = []
    for index, item in enumerate(questions, 1):
        q = item["question"]
        qid = question_id(q)
        previous = saved_items.get(q, {})
        display_question = str(q)
        for prefix_text in ("[AI 생성 질문]", "[재무 확인 질문]", "[규칙 기반 질문]", "[엑셀 원본 질문]"):
            if display_question.startswith(prefix_text):
                display_question = display_question[len(prefix_text):].strip()
        # Keep the first question available immediately; the remainder can
        # be opened individually so mobile users don't scroll through every
        # input at once. Widgets retain their existing keys and saved values.
        with st.expander(f"{index}. {display_question}", expanded=(index == 1)):
            if show_question_detail:
                if item["category"]:
                    st.caption("분류: " + item["category"])
                if item["purpose"]:
                    st.caption("확인 목적: " + item["purpose"])
            if item["related_risk"]:
                notice_card("관련 사업 위험요인", [item["related_risk"]], kind="risk")
            status_key = f"{prefix}_{qid}_status"
            answer_key = f"{prefix}_{qid}_answer"
            evidence_key = f"{prefix}_{qid}_evidence"
            if status_key not in st.session_state:
                initial = previous.get("status", "미확인")
                st.session_state[status_key] = initial if initial in status_options else "미확인"
            if answer_key not in st.session_state:
                st.session_state[answer_key] = str(previous.get("answer") or "")
            if evidence_key not in st.session_state:
                st.session_state[evidence_key] = str(previous.get("evidence") or "")
            status = st.selectbox("확인 상태", status_options, key=status_key)
            answer = st.text_area("현장실사 답변 및 확인 내용", key=answer_key, height=90)
            evidence = st.text_input("확인한 증빙자료(선택)", key=evidence_key, placeholder="예: 매출 계약서, 납품 확인서")
            entries.append({
                "question": q, "answer": answer.strip(), "status": status,
                "evidence": evidence.strip(), "category": item["category"],
                "purpose": item["purpose"], "related_risk": item["related_risk"],
            })

    st.subheader("메모·추가 요청자료")
    secondary_note("추가 요청자료와 미확인 사항을 기록하세요. 확인 상태는 원문 증빙을 검토한 뒤 선택해야 합니다.")
    notes_key = prefix + "_notes"
    docs_key = prefix + "_docs"
    if notes_key not in st.session_state:
        st.session_state[notes_key] = str(saved.get("additional_notes") or "")
    if docs_key not in st.session_state:
        st.session_state[docs_key] = str(saved.get("missing_documents") or "")
    additional_notes = st.text_area("종합 현장실사 메모", key=notes_key, height=120)
    missing_documents = st.text_area("추가 요청자료", key=docs_key, height=100)
    submitted = st.form_submit_button("현장실사 결과 저장" if not is_guest else "체험 결과 임시 보관", type="primary", use_container_width=True)

if submitted:
    record = {
        "company_scope": scope,
        "company_name": company_name,
        "answers": entries,
        "additional_notes": additional_notes.strip(),
        "missing_documents": missing_documents.strip(),
        "is_sample_questions": False,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
    }
    if is_guest:
        st.session_state["inspection_results"] = record
        st.success("현장실사 체험 결과를 현재 세션에 임시 보관했습니다. DB에는 저장하지 않았습니다.")
        render_next_step("app_pages/report.py", label="보고서 작성", key="inspection_report")
        st.stop()
    # Preserve the submitted answers first. Network delays or a failed
    # INSERT must not erase the inspector's work, or trap them before report.
    st.session_state["inspection_results"] = record
    # DB 저장이 확인되기 전에는 영구 저장 완료라고 표시하지 않습니다.
    try:
        with st.spinner("현장실사 내용을 저장하고 있습니다. 연결 상태에 따라 지연될 수 있습니다..."):
            response = get_supabase_client().table("inspection_results").insert({
                "company_id": company_id, "inspection_data": record
            }).execute()
        st.success("현장실사 결과가 Supabase에 저장되었습니다.")
    except Exception as exc:
        st.error(f"현장실사 온라인 저장에 실패했습니다 ({type(exc).__name__}).")
        st.warning(
            "현재 입력한 답변은 이 브라우저 세션에 유지됩니다. "
            "아래 '다음 단계: 보고서 작성'으로 진행할 수 있지만 온라인 저장은 완료되지 않았습니다. "
            "다시 저장하기 전 서버 연결 상태를 확인해 주세요."
        )
        st.caption("서버 지연·연결·권한 문제 중 정확한 원인은 이 화면만으로 확정할 수 없습니다.")

current = st.session_state.get("inspection_results") or {}
if current.get("company_scope") == scope:
    with st.expander("현재 저장·입력된 현장실사 내용 확인"):
        st.write("확인 질문 수:", len(current.get("answers", [])))
        for item in current.get("answers", []):
            st.write(f"**{item.get('question', '')}**")
            st.write("상태:", item.get("status", "미확인"))
            st.write("답변:", item.get("answer") or "미입력")
            if item.get("evidence"):
                st.caption("증빙자료: " + item["evidence"])
        st.write("종합 메모:", current.get("additional_notes") or "미입력")
        st.write("추가 요청자료:", current.get("missing_documents") or "미입력")
    render_next_step("app_pages/report.py", label="보고서 작성", key="inspection_report")
