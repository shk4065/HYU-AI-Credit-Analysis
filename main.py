
import streamlit as st
import fitz
import re

st.set_page_config(
    page_title="AI 기업진단 지원 서비스",
    page_icon="📊",
    layout="wide"
)

st.title("AI 기업진단 지원 서비스")
st.caption("기업자료 분석 및 현장실사 준비를 지원하는 서비스")

st.divider()

st.subheader("① 기업 자료 업로드")

uploaded_files = st.file_uploader(
    "사업계획서 또는 IR 자료 PDF를 업로드하세요.",
    type=["pdf"],
    accept_multiple_files=True
)

# PDF에서 텍스트 추출
all_text = ""

if uploaded_files:
    for uploaded_file in uploaded_files:
        try:
            pdf_document = fitz.open(
                stream=uploaded_file.getvalue(),
                filetype="pdf"
            )

            for page_number, page in enumerate(pdf_document):
                all_text += (
                    f"\n\n--- {uploaded_file.name} "
                    f"{page_number + 1}페이지 ---\n"
                )
                all_text += page.get_text()

            pdf_document.close()

        except Exception as e:
            st.error(f"{uploaded_file.name} 파일 읽기 오류: {e}")

    if all_text.strip():
        st.success("PDF 문서 내용을 읽었습니다.")

        with st.expander("추출된 PDF 내용 확인하기"):
            st.text_area(
                "문서 내용",
                value=all_text,
                height=250
            )

st.divider()

# 기본정보 자동 추출 함수
def find_information(text, patterns):
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return ""


st.subheader("② 기업 기본정보 자동 추출")

if st.button("기업 기본정보 찾기"):
    if not all_text.strip():
        st.warning("먼저 PDF 파일을 업로드해 주세요.")
    else:
        st.session_state["company_name"] = find_information(
            all_text,
            [
                r"기업명\s*[:：]\s*([^\n]+)",
                r"회사명\s*[:：]\s*([^\n]+)",
                r"상호\s*[:：]\s*([^\n]+)"
            ]
        )

        st.session_state["business_type"] = find_information(
            all_text,
            [
                r"업종\s*[:：]\s*([^\n]+)",
                r"사업분야\s*[:：]\s*([^\n]+)"
            ]
        )

        st.session_state["established_date"] = find_information(
            all_text,
            [
                r"설립일\s*[:：]\s*([^\n]+)",
                r"설립연월일\s*[:：]\s*([^\n]+)"
            ]
        )

        st.session_state["employee_count"] = find_information(
            all_text,
            [
                r"직원\s*수\s*[:：]\s*(\d+)\s*명?",
                r"종업원\s*수\s*[:：]\s*(\d+)\s*명?"
            ]
        )

        st.success("기본정보 후보 추출이 완료되었습니다.")

st.divider()

st.subheader("③ 추출 정보 확인 및 수정")
st.caption("자동 추출된 정보는 원본 문서와 대조한 후 수정해 주세요.")

company_name = st.text_input(
    "기업명",
    key="company_name"
)

business_type = st.text_input(
    "업종",
    key="business_type"
)

established_date = st.text_input(
    "설립일",
    key="established_date"
)

employee_count = st.text_input(
    "직원 수",
    key="employee_count"
)

if st.button("기업정보 저장"):
    st.success("기업 기본정보가 화면에 반영되었습니다.")
    st.write("기업명:", company_name)
    st.write("업종:", business_type)
    st.write("설립일:", established_date)
    st.write("직원 수:", employee_count)

st.caption(
    "※ 현재는 문서에 '기업명:', '설립일:'처럼 "
    "항목명이 명시된 경우를 중심으로 추출합니다."
)
