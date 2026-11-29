"""Conservative parser for three-year DART financial-statement tables.

Real Korean DART business reports often display 2025/2024/2023 in three
columns, while the B module needs only the two latest years. This parser
recognizes explicitly titled *consolidated statement bodies*, including
pages where a balance sheet or income statement continues onto the next
page. It never guesses or persists amounts.

Only documented, consecutively numbered years and fully parsed three-column
rows are eligible. The resulting figures remain unverified proposals.
"""
import re
from datetime import date

from analysis_modules.financial_integration import parse_financial_amount


_PAGE_SPLITTER = re.compile(r"(?m)^\s*---\s*.+?\s+(\d+)페이지\s*---\s*$")
_YEAR = re.compile(r"(?<!\d)(20\d{2})(?!\d)")
_UNIT = re.compile(r"단위\s*[:：]?\s*(백만원|천원|원)(?![가-힣])")
_ACCOUNT_NAMES = {
    "revenue": ("매출액", "영업수익"),
    "operating_profit": ("영업이익(손실)", "영업이익", "영업손익"),
    "total_liabilities": ("부채총계",),
    "total_equity": ("자본총계",),
    "current_assets": ("유동자산",),
    "current_liabilities": ("유동부채",),
}
_STATEMENT_TITLES = {
    "연결재무상태표": "balance",
    "연결손익계산서": "income",
    "연결포괄손익계산서": "income",
}
_MONEY = r"(?:\(\s*\d[\d,]*(?:\.\d+)?\s*\)|-?\d[\d,]*(?:\.\d+)?)"
_THREE_MONEY = re.compile(
    r"^\s*(" + _MONEY + r")\s+(" + _MONEY + r")\s+(" + _MONEY + r")\s*$"
)
_FOOTNOTE_PREFIX = re.compile(
    r"^\s*(?:\(\s*주\s*(?:석\s*)?\d+(?:\s*,\s*\d+)*\s*\)"
    r"|주\s*(?:석\s*)?\d+(?:\s*,\s*\d+)*)\s*"
)


def _compact(text):
    return re.sub(r"\s+", "", text or "")


def _pages(text):
    sections = _PAGE_SPLITTER.split(text or "")
    if len(sections) <= 1:
        return [(1, text or "")]
    return [
        (int(sections[i]), sections[i + 1])
        for i in range(1, len(sections) - 1, 2)
    ]


def _headings(lines):
    """Look for exact DART heading lines, never narrative title references."""
    if any("목차" in _compact(line) for line in lines[:8]):
        return []
    found = []
    for i, line in enumerate(lines):
        title = _compact(line)
        if title in _STATEMENT_TITLES:
            found.append((i, _STATEMENT_TITLES[title]))
    return found


def _item(line):
    """Find a named account at the start, excluding longer unrelated labels."""
    for field, labels in _ACCOUNT_NAMES.items():
        for label in labels:
            pattern = r"^\s*\[?\s*" + re.escape(label) + r"\s*\]?(?=\s|\(|$)"
            m = re.match(pattern, line)
            if m:
                return field, line[m.end():].strip()
    return None, None


def _statement_years(lines):
    """Read exactly three descending consecutive reporting years in headings."""
    years = []
    for line in lines[:45]:
        field, _ = _item(line)
        if field:
            break
        compact = _compact(line)
        if not ("년" in compact or re.search(r"20\d{2}[./-]\d{1,2}", compact)
                or ("제" in compact and "기" in compact)):
            continue
        for text in _YEAR.findall(line):
            year = int(text)
            if 2000 <= year <= date.today().year and year not in years:
                years.append(year)
        if len(years) == 3:
            break
    if len(years) != 3:
        return None
    if years != sorted(years, reverse=True):
        # Header printed 2023/2024/2025 order is valid; its order is explicit.
        if sorted(years) != list(range(min(years), max(years) + 1)):
            return None
    if max(years) - min(years) != 2:
        return None
    return years


def _statement_unit(lines):
    for line in lines[:65]:
        m = _UNIT.search(_compact(line))
        if m:
            return m.group(1)
    return None


def _collect_rows(lines, first, last, context, file_name, page_number):
    if not context:
        return []
    eligible = (
        {"total_liabilities", "total_equity", "current_assets", "current_liabilities"}
        if context["kind"] == "balance" else {"revenue", "operating_profit"}
    )
    years = context["years"]
    result = []
    for line in lines[first:last]:
        field, rest = _item(line)
        if field not in eligible:
            continue
        rest = _FOOTNOTE_PREFIX.sub("", rest, count=1)
        m = _THREE_MONEY.fullmatch(rest)
        if not m:
            continue
        values = list(m.groups())
        try:
            if any(parse_financial_amount(v) is None for v in values):
                continue
        except ValueError:
            continue
        by_year = dict(zip(years, values))
        result.append({
            "field": field,
            "previous_year": sorted(years)[-2],
            "current_year": max(years),
            "previous": by_year[sorted(years)[-2]],
            "current": by_year[max(years)],
            "basis": "연결",
            "unit": context["unit"],
            "page": page_number,
            "file": file_name[:120],
            "method": "dart_three_year_columns",
        })
    return result


def extract_three_year_statement_rows(text, file_name="PDF"):
    """Extract 2 newest years from a DART three-column statement.

    Only consecutive PDF pages in a confirmed statement section are parsed.
    A page may finish a balance sheet and begin an income statement, so
    process the prefix as the prior section before the new heading.
    """
    rows = []
    active = None
    previous_page = None
    for page_number, page_text in _pages(text):
        lines = [line.strip() for line in page_text.splitlines() if line.strip()]
        headings = _headings(lines)
        if active is not None and (
            previous_page is None or page_number != previous_page + 1
            or page_number - active["start_page"] > 2
        ):
            active = None
        previous_page = page_number

        if active:
            # A continued section may occupy the first half of the page.
            endpoint = headings[0][0] if headings else len(lines)
            rows.extend(_collect_rows(
                lines, 0, endpoint, active, file_name, page_number
            ))

        for i, (heading_index, kind) in enumerate(headings):
            end = headings[i + 1][0] if i + 1 < len(headings) else len(lines)
            segment = lines[heading_index:end]
            years = _statement_years(segment)
            unit = _statement_unit(segment)
            if not years or not unit:
                active = None
                continue
            active = {
                "kind": kind,
                "years": years,
                "unit": unit,
                "start_page": page_number,
            }
            rows.extend(_collect_rows(
                lines, heading_index + 1, end, active, file_name, page_number
            ))
    return rows
