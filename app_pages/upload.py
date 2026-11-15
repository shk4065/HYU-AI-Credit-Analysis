
import streamlit as st
import fitz
import re

from supabase_client import get_supabase_client

st.title("① 기업자료 업로드")
st.caption("기업의 사업계획서, IR 자료 및 재무제표를 업로드하세요.")


# 문서 종류 자동 분류
def classify_document(file_name):
    name = file_name.lower()

    if "사업계획" in name or "business" in name:
        return "business_plan"
    elif "ir" in name or "투자" in name:
        return "ir"
    elif "재무" in name or "financial" in name:
        return "financial_statement"
    else:
        return "unknown"


# PDF 텍스트 추출
uploaded_files = st.file_uploader(
    "기업 관련 PDF 파일을 업로드하세요.",
    type=["pdf"],
    accept_multiple_files=True
)

all_text = ""
documents = []

if uploaded_files:
    for uploaded_file in uploaded_files:
        try:
            pdf_document = fitz.open(
                stream=uploaded_file.getvalue(),
                filetype="pdf"
            )

            document_text = ""

            for page_number, page in enumerate(pdf_document):
                page_text = page.get_text()
                document_text += (
                    f"\n\n--- {uploaded_file.name} "
                    f"{page_number + 1}페이지 ---\n"
                )
                document_text += page_text

            pdf_document.close()

            all_text += document_text

            documents.append({
                "file_name": uploaded_file.name,
                "document_type": classify_document(uploaded_file.name),
                "text": document_text
            })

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


# 기업정보 자동 추출 함수
def find_information(text, patterns):
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)

        if match:
            return match.group(1).strip()

    return ""


st.subheader("② 기업 기본정보")

if st.button("PDF에서 기업정보 자동 추출"):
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

        st.success("기업정보 후보 추출이 완료되었습니다.")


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


# 기업정보 및 자료 저장
if st.button("기업정보 및 자료 저장"):

    if not company_name.strip():
        st.warning("기업명을 입력해 주세요.")

    else:
        try:
            # 1. Supabase 연결
            supabase = get_supabase_client()

            # 2. 기업 기본정보 저장
            company_payload = {
                "company_name": company_name.strip(),
                "industry": business_type.strip() or None,
                "establishment_date": established_date.strip() or None,
                "employee_count": (
                    int(employee_count)
                    if employee_count.strip().isdigit()
                    else None
                )
            }

            company_response = (
                supabase.table("companies")
                .insert(company_payload)
                .select("id")
                .execute()
            )

            company_id = company_response.data[0]["id"]

            # 3. 업로드 문서 정보 저장
            saved_documents = []

            for document in documents:
                document_payload = {
                    "company_id": company_id,
                    "file_name": document["file_name"],
                    "document_type": document["document_type"],
                    "extracted_text": document["text"]
                }

                supabase.table("documents").insert(
                    document_payload
                ).execute()

                saved_documents.append(document["file_name"])

            # 4. 다음 페이지에서 사용할 데이터 저장
            company_data = {
                "company_id": company_id,
                "company_info": {
                    "company_name": company_name,
                    "industry": business_type,
                    "establishment_date": established_date,
                    "employee_count": employee_count
                },
                "documents": documents,
                "financial_analysis": None
            }

            financial_data = {
                "company_id": company_id,
                "company_name": company_name,
                "currency": "KRW",
                "unit": "원",
                "financials": []
            }

            st.session_state["company_data"] = company_data
            st.session_state["financial_data"] = financial_data
            st.session_state["company_id"] = company_id

            st.success("기업정보와 문서가 Supabase에 저장되었습니다!")
            st.write("기업 고유 ID:", company_id)
            st.write("저장된 문서 수:", len(saved_documents))

            with st.expander("C 담당자 전달 데이터"):
                st.json(company_data)

            with st.expander("B 담당자 전달 데이터"):
                st.json(financial_data)

        except Exception as e:
            st.error("Supabase 저장 중 오류가 발생했습니다.")
            st.exception(e)
