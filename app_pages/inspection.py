import hashlib

import streamlit as st
from supabase_client import get_supabase_client

st.title("③ 현장실사 입력")
st.caption("기업분석 결과를 바탕으로 현장실사 내용을 기록합니다.")

company_data = st.session_state.get("company_data", {})
company_info = company_data.get("company_info", {})
company_id = st.session_state.get("company_id") or company_data.get("company_id")
company_name = company_info.get("company_name", "")

# Streamlit 세션이 초기화된 경우, 업로드 시 표시된 기업 ID로 작업 대상을 복원한다.
# 공개 서비스에서 전체 기업 목록을 노출하지 않도록 직접 ID를 입력받는다.
if not company_id:
    st.info("새로고침으로 기업 선택이 초기화되었습니다. 업로드 화면에서 확인한 기업 고유 ID로 복원해 주세요.")
    restore_id = st.text_input("기업 고유 ID (UUID)", key="inspection_restore_company_id")
    if st.button("저장된 기업 및 실사 결과 불러오기"):
        import uuid
        try:
            valid_id = str(uuid.UUID(restore_id.strip()))
            response = (get_supabase_client().table("companies")
                        .select("id, company_name, industry, establishment_date, employee_count")
                        .eq("id", valid_id).limit(1).execute())
            if not response.data:
                st.error("해당 기업 ID를 찾을 수 없습니다.")
            else:
                record = response.data[0]
                st.session_state["company_id"] = valid_id
                st.session_state["company_data"] = {
                    "company_id": valid_id,
                    "company_info": {
                        "company_name": record.get("company_name", ""),
                        "industry": record.get("industry"),
                        "establishment_date": record.get("establishment_date"),
                        "employee_count": record.get("employee_count"),
                    },
                    "documents": [],
                }
                st.session_state.pop("company_analysis_result", None)
                st.session_state.pop("inspection_results", None)
                st.rerun()
        except ValueError:
            st.error("기업 ID는 올바른 UUID 형식이어야 합니다.")
        except Exception as exc:
            st.error(f"기업 복원 실패: {type(exc).__name__}")
if company_name:
    st.subheader(f"실사 대상 기업: {company_name}")
else:
    st.info("기업자료 업로드 화면에서 기업정보를 먼저 저장해 주세요.")

company_result = st.session_state.get("company_analysis_result", {})
if not company_result and company_id:
    try:
        response = (get_supabase_client().table("company_analyses")
                    .select("analysis_data").eq("company_id", company_id)
                    .order("created_at", desc=True).limit(1).execute())
        if response.data:
            company_result = response.data[0]["analysis_data"]
            st.session_state["company_analysis_result"] = company_result
    except Exception as exc:
        st.warning(f"기업분석 결과 조회 실패: {type(exc).__name__}")

details = company_result.get("question_details") or company_result.get("field_inspection_questions", [])
questions = []
for item in details:
    question = item.get("question", "") if isinstance(item, dict) else str(item)
    if question.strip():
        questions.append(question.strip())

is_sample = not bool(questions)
if is_sample:
    questions = [
        "주요 제품 및 서비스의 실제 매출 발생 현황은 어떠한가요?",
        "주요 고객사 및 거래처와의 계약 관계는 어떻게 유지되고 있나요?",
        "사업계획서에 제시된 매출 목표를 달성하기 위한 근거는 무엇인가요?",
        "핵심 기술 및 제품의 경쟁력은 어떻게 확보하고 있나요?",
        "현재 사업 운영 과정에서 가장 큰 위험요인은 무엇인가요?",
    ]
    st.warning("현재는 예시 질문입니다. Gemini 기업분석을 먼저 실행해 주세요.")

# 기업별·질문별 키를 분리해 다른 기업의 답변이 섞이지 않도록 한다.
scope = str(company_id or company_name or "unsaved")
scope_hash = hashlib.sha256(scope.encode("utf-8")).hexdigest()[:12]
saved = st.session_state.get("inspection_results", {})
if saved.get("company_scope") != scope:
    saved = {}

# Supabase에 inspection_results 테이블이 준비되면 재접속 시에도 조회 가능
if company_id and not saved:
    try:
        response = (get_supabase_client().table("inspection_results")
                    .select("inspection_data").eq("company_id", company_id)
                    .order("created_at", desc=True).limit(1).execute())
        if response.data:
            saved = response.data[0]["inspection_data"] or {}
            saved["company_scope"] = scope
            st.session_state["inspection_results"] = saved
    except Exception:
        st.info("현장실사 DB 저장소가 아직 설정되지 않았거나 조회할 수 없습니다. 입력은 현재 세션에서만 유지됩니다.")

saved_answers = {x.get("question"): x.get("answer", "") for x in saved.get("answers", []) if isinstance(x, dict)}
st.divider()
st.subheader("① 현장실사 질문 및 답변")

with st.form(f"inspection_form_{scope_hash}"):
    answers = []
    for index, question in enumerate(questions):
        key = f"inspection_{scope_hash}_{hashlib.sha256(question.encode('utf-8')).hexdigest()[:12]}"
        if key not in st.session_state:
            st.session_state[key] = saved_answers.get(question, "")
        st.markdown(f"**질문 {index + 1}. {question}**")
        answer = st.text_area("실사 답변 및 확인 내용", key=key, height=100,
                              placeholder="현장에서 확인한 내용을 입력하세요.")
        answers.append({"question": question, "answer": answer})
    st.subheader("② 추가 확인사항")
    notes_key = f"inspection_notes_{scope_hash}"
    docs_key = f"inspection_docs_{scope_hash}"
    if notes_key not in st.session_state:
        st.session_state[notes_key] = saved.get("additional_notes", "")
    if docs_key not in st.session_state:
        st.session_state[docs_key] = saved.get("missing_documents", "")
    additional_notes = st.text_area("추가 메모", key=notes_key, height=120)
    missing_documents = st.text_area("추가 요청 자료", key=docs_key, height=100)
    submitted = st.form_submit_button("현장실사 결과 저장", type="primary")

if submitted:
    inspection_results = {
        "company_scope": scope,
        "company_name": company_name,
        "answers": answers,
        "additional_notes": additional_notes,
        "missing_documents": missing_documents,
        "is_sample_questions": is_sample,
    }
    st.session_state["inspection_results"] = inspection_results
    if not company_id:
        st.warning("현재 세션에 저장했습니다. DB에 저장하려면 업로드 화면에서 기업정보를 먼저 저장해 주세요.")
    else:
        try:
            get_supabase_client().table("inspection_results").insert({
                "company_id": company_id,
                "inspection_data": inspection_results,
            }).execute()
            st.success("현장실사 결과를 Supabase에 저장했습니다.")
        except Exception as exc:
            st.warning(f"현재 세션에만 저장했습니다. DB 저장 실패: {type(exc).__name__}")
            st.error(f"Supabase 오류 상세: {str(exc)}")
            st.caption("오류 코드와 메시지만 공유해 주세요. API 키, 토큰, 개인정보는 공유하지 마세요.")

current = st.session_state.get("inspection_results", {})
if current.get("company_scope") == scope:
    with st.expander("저장된 현장실사 결과 확인"):
        st.json(current)
