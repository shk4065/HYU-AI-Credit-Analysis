
import streamlit as st

st.title("③ 현장실사 입력")
st.caption("기업분석 결과를 바탕으로 현장실사 내용을 기록하고 저장합니다.")

# 업로드한 기업정보 불러오기
company_data = st.session_state.get("company_data", {})
company_info = company_data.get("company_info", {})

company_name = company_info.get("company_name", "")

if company_name:
    st.subheader(f"실사 대상 기업: {company_name}")
else:
    st.info("기업자료 업로드 화면에서 기업정보를 먼저 저장해 주세요.")

st.divider()

# C 담당자의 분석 결과에서 현장실사 질문 가져오기
company_result = st.session_state.get(
    "company_analysis_result", {}
)

questions = company_result.get("field_inspection_questions", [])

# 아직 C 담당자의 질문이 없을 경우 테스트용 질문 사용
is_sample = not questions

if is_sample:
    questions = [
        "주요 제품 및 서비스의 실제 매출 발생 현황은 어떠한가요?",
        "주요 고객사 및 거래처와의 계약 관계는 어떻게 유지되고 있나요?",
        "사업계획서에 제시된 매출 목표를 달성하기 위한 근거는 무엇인가요?",
        "핵심 기술 및 제품의 경쟁력은 어떻게 확보하고 있나요?",
        "현재 사업 운영 과정에서 가장 큰 위험요인은 무엇인가요?"
    ]

if is_sample:
    st.warning(
        "현재는 화면 테스트를 위한 예시 질문입니다. "
        "C 담당자의 분석 기능이 연결되면 실제 질문으로 교체됩니다."
    )

st.subheader("① 현장실사 질문 및 답변")

# 질문별 답변 입력
with st.form("inspection_form"):

    answers = []

    for index, question in enumerate(questions):

        # 질문이 문자열이거나 딕셔너리인 경우 모두 처리
        if isinstance(question, dict):
            question_text = question.get(
                "question",
                question.get("content", str(question))
            )
        else:
            question_text = str(question)

        st.markdown(f"**질문 {index + 1}. {question_text}**")

        answer = st.text_area(
            "실사 답변 및 확인 내용",
            key=f"inspection_answer_{index}",
            height=100,
            placeholder="현장에서 확인한 내용을 입력하세요."
        )

        answers.append({
            "question": question_text,
            "answer": answer
        })

        st.divider()

    st.subheader("② 추가 확인사항")

    additional_notes = st.text_area(
        "추가 메모",
        height=120,
        placeholder="현장에서 추가로 확인한 사항이나 특이사항을 입력하세요.",
        key="inspection_additional_notes"
    )

    missing_documents = st.text_area(
        "추가 요청 자료",
        height=100,
        placeholder="기업에 추가로 요청해야 할 자료를 입력하세요.",
        key="inspection_missing_documents"
    )

    submitted = st.form_submit_button(
        "현장실사 결과 저장",
        type="primary"
    )

# 저장 버튼을 누른 경우
if submitted:

    inspection_results = {
        "company_name": company_name,
        "answers": answers,
        "additional_notes": additional_notes,
        "missing_documents": missing_documents,
        "is_sample_questions": is_sample
    }

    st.session_state["inspection_results"] = inspection_results

    st.success("현장실사 결과가 저장되었습니다.")

# 저장된 결과 확인
saved_results = st.session_state.get("inspection_results")

if saved_results:
    st.divider()

    with st.expander("저장된 현장실사 결과 확인"):
        st.json(saved_results)
