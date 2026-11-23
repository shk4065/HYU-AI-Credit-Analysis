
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

    # 현재 페이지에서 연결·별도 기준 후보 판별
    basis = detect_statement_basis(text)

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


def detect_statement_basis(text: str) -> str:
    """재무제표 제목에서 연결·별도 기준을 판별합니다."""

    import re

    normalized = re.sub(r"\s+", "", text)

    if re.search(
        r"연결(?:재무상태표|손익계산서|포괄손익계산서|현금흐름표)",
        normalized
    ):
        return "연결"

    if re.search(
        r"(?:별도|개별)(?:재무상태표|손익계산서|포괄손익계산서|현금흐름표)",
        normalized
    ):
        return "별도"

    return "확인 필요"


def detect_reporting_years(text: str) -> dict:
    """재무제표의 당기·전기 연도 후보를 찾습니다."""

    import re

    current_match = re.search(
        r"제\s*\d+\s*\(\s*당\s*\)\s*기"
        r".{0,40}?(20\d{2})년",
        text,
        re.DOTALL
    )

    previous_match = re.search(
        r"제\s*\d+\s*\(\s*전\s*\)\s*기"
        r".{0,40}?(20\d{2})년",
        text,
        re.DOTALL
    )

    return {
        "current_year": (
            int(current_match.group(1))
            if current_match else None
        ),
        "previous_year": (
            int(previous_match.group(1))
            if previous_match else None
        ),
        "verified": False
    }

def detect_years_from_header(header_text: str) -> dict:
    """재무제표 열 머리글에서 최신 연도와 직전 연도를 찾습니다."""
    import re

    years = sorted(
        {
            int(year)
            for year in re.findall(r"(?<!\d)(20\d{2})(?!\d)", header_text)
        },
        reverse=True
    )

    if len(years) != 2:
        return {
            "current_year": None,
            "previous_year": None,
            "verified": False
        }

    return {
        "current_year": years[0],
        "previous_year": years[1],
        "verified": False
    }


def find_statement_year_headers(file_path: str) -> list:
    """PDF에서 재무제표 제목과 회계연도 후보를 찾습니다."""

    pdf_path = Path(file_path)

    if not pdf_path.is_file():
        raise FileNotFoundError("PDF 파일을 찾을 수 없습니다.")

    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError("PDF 파일만 읽을 수 있습니다.")

    results = []

    statement_names = [
        "연결재무상태표",
        "연결손익계산서",
        "연결포괄손익계산서",
        "재무상태표",
        "손익계산서",
        "포괄손익계산서",
    ]

    with pymupdf.open(str(pdf_path)) as document:
        if document.needs_pass:
            raise ValueError("암호로 보호된 PDF입니다.")

        for page_number, page in enumerate(document, start=1):
            lines = page.get_text("text", sort=True).splitlines()

            # 제목과 기간 정보가 주로 나타나는 페이지 상단 검사
            header_lines = lines[:25]
            header_text = "\n".join(header_lines)
            normalized = re.sub(r"\s+", "", header_text)

            matched = [
                name for name in statement_names
                if name in normalized
            ]

            if not matched:
                continue

            # 연도는 페이지 상단에서만 탐색
            years = detect_years_from_header(header_text)


            results.append({
                "page": page_number,
                "statement_types": matched,
                "current_year": years["current_year"],
                "previous_year": years["previous_year"],
                "basis": detect_statement_basis(header_text),
                "verified": False,
            })

    return results


def find_financial_statement_sections(file_path: str) -> list:
    """PDF에서 재무제표 본문 시작 페이지 후보를 찾습니다."""
    import re

    results = []
    titles = [
        "연결재무상태표",
        "연결포괄손익계산서",
        "연결손익계산서",
        "재무상태표",
        "포괄손익계산서",
        "손익계산서",
    ]

    with pymupdf.open(file_path) as pdf:
        if pdf.needs_pass:
            raise ValueError("암호가 설정된 PDF입니다.")

        for page_number, page in enumerate(pdf, start=1):
            lines = page.get_text(sort=True).splitlines()

            # 페이지 상단의 제목만 검사
            header = re.sub(r"\s+", "", "\n".join(lines[:8]))

            for title in titles:
                if title not in header:
                    continue

                # 목차에서 흔히 나타나는 점선 제외
                if re.search(r"\.{5,}", "\n".join(lines[:8])):
                    continue

                results.append({
                    "page": page_number,
                    "title": title,
                    "basis": "연결" if title.startswith("연결") else "확인 필요",
                    "verified": False,
                })
                break

    return resultspy


def find_financial_statement_sections(file_path: str) -> list:
    """PDF에서 재무제표 본문 시작 페이지 후보를 찾습니다."""
    import re

    results = []
    titles = [
        "연결재무상태표",
        "연결포괄손익계산서",
        "연결손익계산서",
        "재무상태표",
        "포괄손익계산서",
        "손익계산서",
    ]

    with pymupdf.open(file_path) as pdf:
        if pdf.needs_pass:
            raise ValueError("암호가 설정된 PDF입니다.")

        for page_number, page in enumerate(pdf, start=1):
            lines = page.get_text(sort=True).splitlines()

            # 페이지 상단의 제목만 검사
            header = re.sub(r"\s+", "", "\n".join(lines[:8]))

            for title in titles:
                if title not in header:
                    continue

                # 목차에서 흔히 나타나는 점선 제외
                if re.search(r"\.{5,}", "\n".join(lines[:8])):
                    continue

                results.append({
                    "page": page_number,
                    "title": title,
                    "basis": "연결" if title.startswith("연결") else "확인 필요",
                    "verified": False,
                })
                break

    return results

import re


def classify_financial_section(text: str) -> str:
    """페이지의 제목을 기준으로 재무제표 구간을 분류합니다."""

    lines = [re.sub(r"\s+", "", line) for line in text.splitlines()]
    lines = [line for line in lines if line]

    # 제목은 페이지 앞부분에서 우선 확인
    header_lines = lines[:12]

    for line in header_lines:
        if line in ("주석", "연결재무제표주석", "연결재무제표에대한주석"):
            return "notes"

        if line in ("연결재무제표", "(첨부)연결재무제표"):
            return "consolidated_start"

        if line in ("연결재무상태표", "연결손익계산서",
                    "연결포괄손익계산서", "연결자본변동표",
                    "연결현금흐름표"):
            return "consolidated_statement"

    return "other"

def find_consolidated_body(file_path: str) -> dict:
    """PDF에서 연결재무제표 본문 구간을 찾습니다."""
    import re
    import pymupdf

    statement_names = (
        "연결재무상태표",
        "연결손익계산서",
        "연결포괄손익계산서",
        "연결자본변동표",
        "연결현금흐름표",
    )

    start_page = None
    end_page = None
    found_statements = set()

    with pymupdf.open(file_path) as document:
        for index, page in enumerate(document):
            page_number = index + 1

            lines = [
                re.sub(r"\s+", "", line)
                for line in page.get_text(sort=True).splitlines()
                if line.strip()
            ]

            # 실제 본문 제목 후보만 확인
            headers = lines

            if start_page is None:
                for line in headers:
                    if re.fullmatch(r"(?:\d+[-.]?)?연결재무제표", line):
                        start_page = page_number
                        break

            if start_page is None:
                continue

            for line in headers:
                if line in statement_names:
                    found_statements.add(line)

                # 연결재무제표 주석 시작
                if re.fullmatch(
                    r"(?:\d+[-.]?)?(?:연결재무제표)?(?:에대한)?주석",
                    line,
                ):
                    end_page = page_number
                    break

            if end_page is not None:
                break

    return {
        "start_page": start_page,
        "end_page": end_page,
        "statement_types": sorted(found_statements),
        "verified": False,
    }