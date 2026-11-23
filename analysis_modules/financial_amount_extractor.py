
import re


def parse_financial_amount(value: str) -> int | None:
    """재무제표의 금액 문자열을 정수로 변환합니다."""

    if value is None:
        return None

    text = str(value).strip().replace(",", "").replace(" ", "")

    if text in {"", "-", "—", "–"}:
        return None

    # 괄호로 표시된 금액은 음수로 처리합니다.
    if re.fullmatch(r"\(\d+\)", text):
        return -int(text[1:-1])

    # 일반 양수와 음수를 처리합니다.
    if re.fullmatch(r"[+-]?\d+", text):
        return int(text)

    return None


def extract_financial_rows(
    rows: list[list[str]],
    years: list[str],
) -> dict:
    """가상 재무제표 표를 연도별 재무 데이터로 변환합니다."""

    item_mapping = {
        "매출액": "revenue",
        "영업이익": "operating_profit",
        "자산총계": "total_assets",
        "부채총계": "total_liabilities",
        "자본총계": "total_equity",
        "유동자산": "current_assets",
        "유동부채": "current_liabilities",
    }

    result = {year: {} for year in years}

    for row in rows:
        if not row:
            continue

        item_name = str(row[0]).strip()
        item_key = item_mapping.get(item_name)

        if item_key is None:
            continue

        for index, year in enumerate(years, start=1):
            if index >= len(row):
                continue

            amount = parse_financial_amount(row[index])

            if amount is not None:
                result[year][item_key] = amount

    return result


def extract_financial_data_from_pdf(
    pdf_path: str,
    years: list[str],
    start_page: int,
    end_page: int,
) -> dict:
    """PDF 재무제표 구간의 표에서 연도별 재무금액을 추출합니다.

    페이지 번호는 1부터 시작하며, end_page도 포함합니다.
    """
    import pdfplumber

    if not years:
        raise ValueError("years에는 최소 하나의 회계연도가 필요합니다.")

    if start_page < 1 or end_page < start_page:
        raise ValueError("PDF 페이지 범위가 올바르지 않습니다.")

    result = {year: {} for year in years}

    with pdfplumber.open(pdf_path) as pdf:
        if end_page > len(pdf.pages):
            raise ValueError("PDF 전체 페이지 수를 초과했습니다.")

        for page_number in range(start_page, end_page + 1):
            page = pdf.pages[page_number - 1]

            for table in page.extract_tables() or []:
                if not table:
                    continue

                extracted = extract_financial_rows(table, years)

                for year, items in extracted.items():
                    # 동일 항목이 반복되면 첫 번째로 추출한 값을 유지
                    for key, amount in items.items():
                        result[year].setdefault(key, amount)

    return result
