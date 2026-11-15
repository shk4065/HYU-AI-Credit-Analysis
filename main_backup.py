
import streamlit as st
import fitz
import re

# --------------------------------------------------
# 1. 화면 기본 설정
# --------------------------------------------------

st.set_page_config(
    page_title="AI 기업진단 지원 서비스",
    page_icon="📊",
    layout="wide"
)

st.title("AI 기업진단 지원 서비스")
st.caption("기업자료 분석 및 현장실사 준비를 지원하는 서비스")

st.divider()


# --------------------------------------------------
# 2. 기업 자료 업로드
# --------------------------------------------------

st.subheader("① 기업 자료 업로드")

uploaded_files = st.file_uploader(
    "사업계획서, IR 자료 또는 재무제표 PDF를 업로드하세요.",
    type=["pdf"],
    accept_multiple_files=True
)


# --------------------------------------------------
# 3. PDF 텍스트 추출 및 문서별 저장
# --------------------------------------------------

all_text = ""
documents = []


def classify_document(file_name):
    """파일명으로 문서 종류를 간단하게 분류"""

    name = file_name.lower()

    if "사업계획" in name or "business" in name:
        return "business_plan"

    elif "ir" in name or "투자" in name:
        return "ir"

    elif "재무" in name or "financial" in name:
        return "financial_statement"

    else:
        return "unknown"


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

            # 전체 문서 텍스트 저장
            all_text += document_text

            # 문서별 데이터 저장
            documents.append({
                "file_name": uploaded_file.name,
                "document_type": classify_document(
                    uploaded_file.name
                ),
                "text": document_text
            })

        except Exception as e:
            st.error(
                f"{uploaded_file.name} 파일 읽기 오류: {e}"
            )

    if all_text.strip():

        st.success(
            f"PDF {len(documents)}개 문서 내용을 읽었습니다."
        )

        with st.expander("추출된 PDF 내용 확인하기"):

            st.text_area(
                "문서 내용",
                value=all_text,
                height=250
            )


st.divider()


# --------------------------------------------------
# 4. 기본정보 자동 추출 함수
# --------------------------------------------------

def find_information(text, patterns):

    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if match:
            return match.group(1).strip()

    return ""


# --------------------------------------------------
# 5. 기업 기본정보 자동 추출
# --------------------------------------------------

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


# --------------------------------------------------
# 6. 추출 정보 확인 및 수정
# --------------------------------------------------

st.subheader("③ 추출 정보 확인 및 수정")

st.caption(
    "자동 추출된 정보는 원본 문서와 대조한 후 수정해 주세요."
)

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


# --------------------------------------------------
# 7. 기업정보 저장 및 B·C 전달 데이터 생성
# --------------------------------------------------

st.divider()

st.subheader("④ 기업정보 저장")

if st.button("기업정보 저장"):

    if not company_name.strip():

        st.warning("기업명을 입력해 주세요.")

    else:

        # C에게 전달할 기업 분석 데이터
        company_data = {

            "company_info": {
                "company_name": company_name,
                "industry": business_type,
                "establishment_date": established_date,
                "employee_count": employee_count
            },

            "documents": documents,

            # B의 분석 결과가 아직 없으므로 None
            "financial_analysis": None
        }

        # B에게 전달할 재무 데이터
        # 실제 재무제표 숫자 추출 기능은 추후 구현
        financial_data = {
            "company_name": company_name,
            "currency": "KRW",
            "unit": "원",
            "financials": []
        }

        # Streamlit 세션에 저장
        st.session_state["company_data"] = company_data

        st.session_state["financial_data"] = financial_data

        st.success("기업정보 및 분석 전달 데이터가 저장되었습니다.")


# --------------------------------------------------
# 8. 저장된 데이터 확인
# --------------------------------------------------

if "company_data" in st.session_state:

    st.divider()

    st.subheader("⑤ B·C 분석 전달 데이터 확인")

    with st.expander("C에게 전달할 기업 분석 데이터"):

        st.json(
            st.session_state["company_data"]
        )

    with st.expander("B에게 전달할 재무 분석 데이터"):

        st.json(
            st.session_state["financial_data"]
        )

    st.info(
        "현재는 기업 기본정보와 PDF 텍스트까지 준비된 상태입니다. "
        "재무제표 숫자 추출과 B·C 분석 함수 연결은 추후 진행합니다."
    )


# --------------------------------------------------
# 9. 안내
# --------------------------------------------------

st.caption(
    "※ PDF에서 텍스트를 추출하는 방식으로, "
    "이미지 형태로 저장된 스캔 문서는 OCR 기능이 추가로 필요합니다."
)

st.caption(
    "※ 현재 자동 추출은 문서에 항목명이 명시된 경우를 중심으로 작동합니다."
)
