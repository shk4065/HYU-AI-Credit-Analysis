
from pathlib import Path
import pymupdf


def extract_text_from_pdf(file_path: str) -> str:
    """PDF 파일에서 텍스트를 추출합니다."""

    pdf_path = Path(file_path)

    if not pdf_path.is_file():
        raise FileNotFoundError(
            f"PDF 파일을 찾을 수 없습니다: {file_path}"
        )

    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError("PDF 파일만 읽을 수 있습니다.")

    extracted_pages = []

    with pymupdf.open(str(pdf_path)) as document:
        if document.needs_pass:
            raise ValueError("암호로 보호된 PDF입니다.")

        for page_number, page in enumerate(document, start=1):
            page_text = page.get_text("text", sort=True)

            extracted_pages.append(
                f"\n--- PDF {page_number}페이지 ---\n"
                + page_text
            )

    return "\n".join(extracted_pages)

def find_financial_pages(file_path: str) -> list:
    """재무제표 관련 내용이 있는 PDF 페이지 번호를 찾습니다."""

    pdf_path = Path(file_path)

    if not pdf_path.is_file():
        raise FileNotFoundError(
            f"PDF 파일을 찾을 수 없습니다: {file_path}"
        )

    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError("PDF 파일만 읽을 수 있습니다.")

    keywords = [
        "재무상태표",
        "손익계산서",
        "포괄손익계산서",
        "현금흐름표",
    ]

    matched_pages = []

    with pymupdf.open(str(pdf_path)) as document:
        if document.needs_pass:
            raise ValueError("암호로 보호된 PDF입니다.")

        for page_number, page in enumerate(document, start=1):
            text = page.get_text("text", sort=True)

            found_keywords = [
                keyword for keyword in keywords
                if keyword in text
            ]

            if found_keywords:
                matched_pages.append({
                    "page": page_number,
                    "keywords": found_keywords
                })

    return matched_pages


import re


def extract_financial_candidates(file_path: str) -> list:
    """PDF 재무제표에서 검증할 금액 후보를 추출합니다."""

    pdf_path = Path(file_path)

    if not pdf_path.is_file():
        raise FileNotFoundError(
            f"PDF 파일을 찾을 수 없습니다: {file_path}"
        )

    candidates = []

    target_items = {
        "매출액": "revenue",
        "영업이익": "operating_profit",
        "영업수익": "revenue",
        "자산총계": "total_assets",
        "부채총계": "total_liabilities",
        "자본총계": "total_equity",
        "유동자산": "current_assets",
        "유동부채": "current_liabilities",
    }

    with pymupdf.open(str(pdf_path)) as document:
        if document.needs_pass:
            raise ValueError("암호로 보호된 PDF입니다.")

        for page_number, page in enumerate(document, start=1):
            text = page.get_text("text", sort=True)

            for line in text.splitlines():
                normalized = re.sub(r"\s+", "", line)

                for korean_name, english_name in target_items.items():
                    if not normalized.startswith(korean_name):
                        continue

                    amounts = re.findall(
                        r"(?<!\d)\(?-?\d{1,3}(?:,\d{3})+\)?(?!\d)",
                        line
                    )

                    if amounts:
                        candidates.append({
                            "page": page_number,
                            "item": english_name,
                            "label": korean_name,
                            "raw_line": line.strip(),
                            "amounts": amounts,
                            "verified": False
                        })

    return candidates


def inspect_financial_page(file_path: str, page_number: int) -> dict:
    """PDF 페이지의 재무제표 기준 정보를 확인합니다."""

    pdf_path = Path(file_path)

    if not pdf_path.is_file():
        raise FileNotFoundError("PDF 파일을 찾을 수 없습니다.")

    with pymupdf.open(str(pdf_path)) as document:
        if document.needs_pass:
            raise ValueError("암호로 보호된 PDF입니다.")

        if page_number < 1 or page_number > len(document):
            raise ValueError("유효하지 않은 페이지 번호입니다.")

        text = document[page_number - 1].get_text(
            "text", sort=True
        )

    normalized = re.sub(r"\s+", "", text)

    # 재무제표 종류는 제목에 근거해 후보로만 판별
    statement_types = [
        name for name in [
            "재무상태표",
            "손익계산서",
            "포괄손익계산서",
            "현금흐름표"
        ]
        if name in normalized
    ]

    # 연결/별도 여부는 문서 전체가 아닌 현재 페이지에서만 검사
    if "연결재무제표" in normalized or "연결손익계산서" in normalized:
        basis = "연결 후보"
    elif "별도재무제표" in normalized or "별도손익계산서" in normalized:
        basis = "별도 후보"
    else:
        basis = "확인 필요"

    years = sorted(set(
        int(year)
        for year in re.findall(r"20\d{2}", text)
    ))

    # 단위는 현재 페이지에서 명시적으로 확인된 경우만 기록
    unit_matches = re.findall(
        r"단위\s*[:：]\s*(원|천원|백만원)",
        text
    )
    units = sorted(set(unit_matches))

    return {
        "page": page_number,
        "statement_types": statement_types,
        "basis": basis,
        "years_found": years,
        "units_found": units,
        "verified": False
    }
