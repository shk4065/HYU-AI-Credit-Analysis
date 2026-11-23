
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
    years: list[str] | None = None,
    start_page: int = 1,
    end_page: int | None = None,
    reporting_year: int | None = None,
) -> dict:
    """PDF 표에서 재무금액을 추출합니다.

    years가 None이면 표 머리글에서 회계연도를 자동 탐지합니다.
    reporting_year를 지정하면 당기·전기 표도 인식합니다.
    페이지 번호는 1부터 시작하며 end_page도 포함합니다.
    """
    import pdfplumber

    if years is not None and not years:
        raise ValueError("years는 비어 있을 수 없습니다.")

    if start_page < 1:
        raise ValueError("시작 페이지는 1 이상이어야 합니다.")

    result = {}

    with pdfplumber.open(pdf_path) as pdf:
        last_page = len(pdf.pages) if end_page is None else end_page

        if last_page < start_page or last_page > len(pdf.pages):
            raise ValueError("PDF 페이지 범위가 올바르지 않습니다.")

        detected_years = years

        for page_number in range(start_page, last_page + 1):
            page = pdf.pages[page_number - 1]

            for table in page.extract_tables() or []:
                if not table:
                    continue

                if detected_years is None:
                 detected_years = detect_table_years(table)

                 if not detected_years:
                  detected_years = detect_multiline_table_years(table)

                  if not detected_years and reporting_year is not None:
                     detected_years = detect_relative_years(
                      table, reporting_year
                    )

                if not detected_years:
                    continue

                extracted = extract_financial_rows(table, detected_years)

                for year, items in extracted.items():
                    result.setdefault(year, {})

                    for key, amount in items.items():
                        result[year].setdefault(key, amount)

    if detected_years:
        for year in detected_years:
            result.setdefault(year, {})

    return result


def detect_table_years(table: list[list[str]]) -> list[str]:
    """재무제표 표의 머리글에서 회계연도를 추출합니다."""
    import re

    if not table:
        return []

    # 표의 첫 5개 행에서 연도 후보를 찾습니다.
    for row in table[:5]:
        years = []

        for cell in row:
            if cell is None:
                continue

            text = str(cell)
            matches = re.findall(r"(?<!\d)(20\d{2})(?!\d)", text)

            for year in matches:
                if year not in years:
                    years.append(year)

        if len(years) >= 2:
            return years

    return []



def detect_relative_years(
    table: list[list[str]],
    reporting_year: int,
) -> list[str]:
    """당기·전기 및 복합 머리글을 실제 회계연도로 변환합니다."""
    import re

    if not 2000 <= reporting_year <= 2100:
        raise ValueError("올바른 보고서 기준연도를 입력해야 합니다.")

    if not table:
        return []

    for row in table[:5]:
        detected = []

        for cell in row:
            text = str(cell or "").strip()

            # 제25기(당기), 당기, 제24기(전기) 등을 인식
            if re.search(r"(?<![가-힣])당기(?![가-힣])", text):
                detected.append(str(reporting_year))
            elif re.search(r"(?<![가-힣])전기(?![가-힣])", text):
                detected.append(str(reporting_year - 1))

        if len(detected) >= 2:
            return detected

    return []


def detect_multiline_table_years(
    table: list[list[str]],
) -> list[str]:
    """여러 행으로 나뉜 머리글에서 열 순서대로 회계연도를 탐지합니다."""
    import re

    if not table:
        return []

    # 첫 번째 열은 재무항목 이름이므로 제외
    max_columns = max((len(row) for row in table[:5] if row), default=0)
    if max_columns < 3:
        return []

    years = []

    for col_index in range(1, max_columns):
        detected_year = None

        for row in table[:5]:
            if not row or col_index >= len(row):
                continue

            cell = str(row[col_index] or "")
            match = re.search(r"(?<!\d)(20\d{2})(?!\d)", cell)

            if match:
                detected_year = match.group(1)
                break

        if detected_year is None:
            return []

        years.append(detected_year)

    return years
