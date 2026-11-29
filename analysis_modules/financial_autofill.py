"""Conservative two-year financial-statement prefill from existing PDF text.

No database calls or automatic calculations. Values remain unverified until
the reviewer compares both years, reporting basis and unit with the PDF.
"""
import re
from datetime import date

from analysis_modules.financial_integration import METRIC_FIELDS


_PAGES = re.compile(r"(?m)^\s*---\s*.+?\s+(\d+)페이지\s*---\s*$")
_LABELS = {
    "revenue": ("매출액", "영업수익", "매출"),
    "operating_profit": ("영업이익(손실)", "영업이익", "영업손익", "영업손실"),
    "total_liabilities": ("부채총계", "부채합계"),
    "total_equity": ("자본총계", "자본합계"),
    "current_assets": ("유동자산",),
    "current_liabilities": ("유동부채",),
}
_STATEMENTS = (
    ("연결재무상태표", "balance", "연결"),
    ("연결포괄손익계산서", "income", "연결"),
    ("연결손익계산서", "income", "연결"),
    ("별도재무상태표", "balance", "별도"),
    ("별도포괄손익계산서", "income", "별도"),
    ("별도손익계산서", "income", "별도"),
    ("재무상태표", "balance", "확인 필요"),
    ("포괄손익계산서", "income", "확인 필요"),
    ("손익계산서", "income", "확인 필요"),
)
_NUMBER = re.compile(r"(?<![\w])(?:\(\s*-?\d[\d,]*(?:\.\d+)?\s*\)|-?\d[\d,]*(?:\.\d+)?)(?![\w])")
_YEAR = re.compile(r"(?<!\d)(20\d{2})(?!\d)")
_UNIT = re.compile(r"단위\s*[:：]?\s*(백만원|천원|원)(?![가-힣])")
_ALLOWED_AMOUNT_LINE = re.compile(r"[\s()\d,.\-]+")
_ROW_PREFIX = re.compile(r"^(?:(?:[IVXⅠⅡⅢⅣⅤⅥ]+[.)]?)|(?:\d+[.)]))")


def _compact(text):
    return re.sub(r"\s+", "", text or "")


def _pages(text):
    chunks = _PAGES.split(text or "")
    if len(chunks) <= 1:
        return [(1, text or "")]
    return [(int(chunks[i]), chunks[i + 1]) for i in range(1, len(chunks) - 1, 2)]


def _statement(lines):
    """Only recognize an actual standalone statement title near the top."""
    top = [_compact(line) for line in lines[:16]]
    if any("목차" in line or "....." in line or "····" in line for line in top[:8]):
        return None
    for line in top[:12]:
        # A footnote-section title before the statement title ends the scan.
        # In a real statement, the column heading '주석' may appear *after*
        # '연결재무상태표' and must not suppress the entire financial page.
        if re.fullmatch(r"(?:연결재무제표)?(?:에대한)?주석", line):
            return None
        title = _ROW_PREFIX.sub("", line)
        for name, kind, basis in _STATEMENTS:
            if title == name or title.startswith(name + "(단위"):
                return kind, basis
    return None


def _years(lines):
    """Find 2 reporting years in the heading, not anywhere in the narrative."""
    seen = []
    for line in lines[:38]:
        compact = _compact(line)
        if not ("년" in compact or "당기" in compact or "전기" in compact
                or re.fullmatch(r"(?:20\d{2}){2}", compact)
                or re.fullmatch(r"20\d{2}", compact)):
            continue
        for raw in _YEAR.findall(line):
            year = int(raw)
            if year > date.today().year or year < 2000:
                continue
            if year not in seen:
                seen.append(year)
        if len(seen) >= 2:
            break
    if len(seen) != 2 or abs(seen[0] - seen[1]) != 1:
        return None
    return seen


def _unit(lines):
    for line in lines[:45]:
        match = _UNIT.search(_compact(line))
        if match:
            return match.group(1)
    return None


def _field_for_line(line):
    # Find the label using compacted text, but preserve whitespace between
    # the numeric columns. Collapsing the entire line merges 1,200 2,400.
    raw = re.sub(r"^\s*(?:(?:[IVXⅠⅡⅢⅣⅤⅥ]+|\d+)[.)]\s*)", "", line).lstrip(" .:")
    text = _compact(raw)
    for field, labels in _LABELS.items():
        for label in labels:
            if text.startswith(label):
                remainder = text[len(label):]
                if remainder and remainder[0] not in "0123456789()-:,.":
                    continue
                count = 0
                for i, character in enumerate(raw):
                    if not character.isspace():
                        count += 1
                    if count == len(label):
                        return field, raw[i + 1:]
    return None, None


def _parse_amounts(raw):
    """Preserve raw strings; commas and parentheses are validated downstream."""
    raw = raw.strip()
    if not raw or not _ALLOWED_AMOUNT_LINE.fullmatch(raw):
        return []
    amounts = _NUMBER.findall(raw)
    if len(amounts) == 2:
        return amounts
    # One preceding footnote number, followed by two values.
    if len(amounts) == 3 and re.fullmatch(r"\d{1,2}", amounts[0]):
        return amounts[1:]
    return []


def _row_amounts(lines, index, remainder):
    """Read inline columns or a few numeric-only lines that follow a label."""
    inline = _parse_amounts(remainder)
    if inline:
        return inline
    tokens = []
    if remainder.strip() and _ALLOWED_AMOUNT_LINE.fullmatch(remainder):
        tokens.extend(_NUMBER.findall(remainder))
    for next_line in lines[index + 1:index + 7]:
        line = next_line.strip()
        if not line:
            continue
        if not _ALLOWED_AMOUNT_LINE.fullmatch(line):
            break
        tokens.extend(_NUMBER.findall(line))
        if len(tokens) > 3:
            break
    if len(tokens) == 2:
        return tokens
    if len(tokens) == 3 and re.fullmatch(r"\d{1,2}", tokens[0]):
        return tokens[1:]
    return []


def _read_statement_rows(lines, kind, years, source):
    expected = (
        {"total_liabilities", "total_equity", "current_assets", "current_liabilities"}
        if kind == "balance" else {"revenue", "operating_profit"}
    )
    current_year, previous_year = max(years), min(years)
    result = []
    for i, line in enumerate(lines):
        field, remainder = _field_for_line(line)
        if field not in expected:
            continue
        values = _row_amounts(lines, i, remainder)
        if not values:
            continue
        by_year = dict(zip(years, values))
        result.append({
            "field": field,
            "current": by_year[current_year],
            "previous": by_year[previous_year],
            "source": source,
        })
    return result


def extract_financial_draft(documents):
    """Return only unambiguous statement values in one basis/unit/year pair.

    Documents are existing session/DB records containing file_name and
    text with --- filename N페이지 --- boundaries, so no PDF file or
    credential is persisted and no new database tables are required.
    """
    grouped = {}
    skipped = {"unknown_basis": 0, "unknown_year": 0, "unknown_unit": 0}
    for document in (documents or []):
        if not isinstance(document, dict):
            continue
        name = str(document.get("file_name") or "PDF")[:120]
        for page, text in _pages(document.get("text") or ""):
            lines = [x.strip() for x in text.splitlines() if x.strip()]
            statement = _statement(lines)
            if not statement:
                continue
            kind, basis = statement
            if basis == "확인 필요":
                skipped["unknown_basis"] += 1
                continue
            years = _years(lines)
            if not years:
                skipped["unknown_year"] += 1
                continue
            unit = _unit(lines)
            if not unit:
                skipped["unknown_unit"] += 1
                continue
            group_key = (min(years), max(years), basis, unit)
            rows = _read_statement_rows(lines, kind, years, (name, page))
            for row in rows:
                group = grouped.setdefault(group_key, {})
                group.setdefault(row["field"], []).append(row)

    base = {
        "previous_year": None, "current_year": None,
        "basis": None, "unit": None, "values": {},
        "sources": {}, "warnings": [], "skipped": skipped,
        "verified": False,
    }
    if not grouped:
        base["warnings"].append(
            "연결/별도 기준, 2개 회계연도, 금액 단위가 표시된 재무제표에서 확정 가능한 두 열을 찾지 못했습니다. 원본을 확인하고 직접 입력해 주세요."
        )
        return base

    # Never merge separate and consolidated statements or mixed reporting units.
    ranked = []
    for key, group in grouped.items():
        usable = sum(1 for rows in group.values()
                     if len(set((r["previous"], r["current"]) for r in rows)) == 1)
        ranked.append((1 if key[2] == "연결" else 0, usable, key))
    ranked.sort(key=lambda item: (item[0], item[1], item[2][1]), reverse=True)
    chosen = ranked[0][2]
    # Equal-priority conflicting groups (different units or years) are unsafe.
    ties = [key for basis_priority, usable, key in ranked
            if basis_priority == ranked[0][0] and usable == ranked[0][1] and key != chosen]
    if ties:
        base["warnings"].append(
            "회계연도 또는 단위가 다른 복수 재무제표의 우선순위가 같아 자동 입력을 보류했습니다."
        )
        return base

    previous_year, current_year, basis, unit = chosen
    base.update({"previous_year": previous_year, "current_year": current_year,
                 "basis": basis, "unit": unit})
    for field, _ in METRIC_FIELDS:
        rows = grouped[chosen].get(field, [])
        if not rows:
            continue
        unique = {(r["previous"], r["current"]) for r in rows}
        if len(unique) != 1:
            base["warnings"].append(f"{field}: 동일 항목의 원문 금액이 달라 자동 입력에서 제외했습니다.")
            continue
        row = rows[0]
        base["values"][field] = {
            "previous": row["previous"], "current": row["current"],
        }
        base["sources"][field] = {"file": row["source"][0], "page": row["source"][1]}

    missing = [label for field, label in METRIC_FIELDS if field not in base["values"]]
    if missing:
        base["warnings"].append("추출되지 않은 항목은 빈칸으로 둡니다: " + ", ".join(missing))
    if len(grouped) > 1:
        base["warnings"].append(
            f"복수의 재무제표/회계연도/단위 후보 중 {basis} {previous_year}~{current_year}년({unit})만 사용했습니다."
        )
    return base
