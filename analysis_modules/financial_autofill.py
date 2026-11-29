"""Conservative two-year financial-statement prefill from existing PDF text.

No database calls or automatic calculations. Values remain unverified until
the reviewer compares both years, reporting basis and unit with the PDF.
"""
import re
from datetime import date

from analysis_modules.financial_integration import METRIC_FIELDS
from analysis_modules.dart_three_year import extract_three_year_statement_rows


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
    """Recognize standalone financial statement headings even after long headers.

    Return (kind, basis, heading_line_number) or None. A prose reference to
    a table does not qualify; company and period headers may precede the title.
    """
    top = [_compact(line) for line in lines[:65]]
    if any("목차" in line or re.search(r"[.·]{5,}", line) for line in top[:14]):
        return None
    for index, line in enumerate(top):
        if re.fullmatch(r"(?:연결재무제표)?(?:에대한)?주석", line):
            return None
        title = _ROW_PREFIX.sub("", line)
        title = re.sub(r"^(?:[가-힣]|\(\d+\))[.)]", "", title)
        for name, kind, basis in _STATEMENTS:
            if title == name or re.fullmatch(
                re.escape(name) + r"\((?:단위|제\d+기)[^)]{0,30}\)", title
            ):
                return kind, basis, index
    return None



def _years(lines):
    """Identify two adjacent statement reporting years from its header."""
    seen = []
    for line in lines[:85]:
        compact = _compact(line)
        if not ("년" in compact or "당기" in compact or "전기" in compact
                or ("제" in compact and "기" in compact)
                or re.search(r"20\d{2}[./-]\d{1,2}", compact)
                or re.fullmatch(r"(?:20\d{2}){1,2}", compact)):
            continue
        for raw in _YEAR.findall(line):
            year = int(raw)
            if 2000 <= year <= date.today().year and year not in seen:
                seen.append(year)
        if len(seen) >= 2:
            break
    return seen if len(seen) == 2 and abs(seen[0] - seen[1]) == 1 else None



def _unit(lines):
    for line in lines[:100]:
        match = _UNIT.search(_compact(line))
        if match:
            return match.group(1)
    return None



def _field_for_line(line):
    """Identify a statement account label even when note references follow it.

    Text extraction often yields "유 동 자 산   주석 5   123  100".
    We use compact text to identify the label but preserve numeric whitespace.
    """
    raw = re.sub(
        r"^\s*(?:(?:[IVXⅠⅡⅢⅣⅤⅥ]+|\d+|[가-힣])[.)]\s*)",
        "", line
    ).lstrip(" .:")
    compact = _compact(raw)
    for field, labels in _LABELS.items():
        for label in labels:
            if not compact.startswith(label):
                continue
            count = 0
            for i, character in enumerate(raw):
                if not character.isspace():
                    count += 1
                if count == len(label):
                    remainder = raw[i + 1:].lstrip(" \t:：.")
                    # Never match '매출' as a prefix of '매출원가', and do
                    # not consume narrative phrases as financial rows.
                    if remainder and not (
                        remainder[0] in "0123456789()-−"
                        or remainder.startswith(("주석", "註", "Note", "note"))
                    ):
                        continue
                    return field, remainder
    return None, None


_AMOUNT_TOKEN = re.compile(
    r"(?:\(\s*-?\d[\d,]*(?:\.\d+)?\s*\)|-?\d[\d,]*(?:\.\d+)?)"
)
_PLAIN_NUMERIC = re.compile(r"[\s()\d,.\-]+")
_NOTE_NUMBER = r"\d{1,2}(?:\s*,\s*\d{1,2}){0,3}"
_NOTE_EXPR = rf"(?:\(?주석\s*\(?{_NOTE_NUMBER}\)?\)?|\(?(?:Note|note)\s*\(?{_NOTE_NUMBER}\)?\)?)"
_NOTE_ONLY = re.compile(rf"^\s*{_NOTE_EXPR}\s*$")
# Require a whitespace separator after the reference; never swallow columns.
_NOTE_PREFIX = re.compile(rf"^\s*{_NOTE_EXPR}(?=\s|$)\s*")


def _amount_tokens(raw):
    """Return amount candidates only when the whole tail is numeric.

    Ignore an explicit note reference, never ignore arbitrary text or an
    uncertain third-year amount. No value/zero is inferred from blanks/dashes.
    """
    raw = raw.strip().replace("−", "-")
    raw = _NOTE_PREFIX.sub("", raw, count=1).strip()
    if not raw or not _PLAIN_NUMERIC.fullmatch(raw):
        return []
    numbers = _AMOUNT_TOKEN.findall(raw)
    # Ensure tokens cover the original string without textual residue.
    residue = _AMOUNT_TOKEN.sub("", raw)
    if residue.strip(" \t,"):
        return []
    if len(numbers) == 2:
        return numbers
    # A short standalone note number followed by two statement columns.
    if len(numbers) == 3 and re.fullmatch(r"\d{1,2}", numbers[0]):
        return numbers[1:]
    return []


def _row_amounts(lines, index, remainder):
    """Read two year columns in the same line or separated text blocks.

    Skip at most one explicit footnote line, stop before the next account,
    and refuse 4+ numeric values rather than guessing column positions.
    """
    inline = _amount_tokens(remainder)
    if inline:
        return inline

    raw = remainder.strip()
    if raw and not (
        _PLAIN_NUMERIC.fullmatch(raw)
        or _NOTE_ONLY.fullmatch(raw)
        or _NOTE_PREFIX.match(raw) and _PLAIN_NUMERIC.fullmatch(
            _NOTE_PREFIX.sub("", raw, count=1)
        )
    ):
        return []

    tokens = []
    if raw and _NOTE_PREFIX.match(raw):
        raw = _NOTE_PREFIX.sub("", raw, count=1)
    if raw and _PLAIN_NUMERIC.fullmatch(raw):
        tokens.extend(_AMOUNT_TOKEN.findall(raw))

    skip_note = 0
    for next_line in lines[index + 1:index + 11]:
        line = next_line.strip()
        if not line:
            continue
        if _NOTE_ONLY.fullmatch(line) and skip_note == 0:
            skip_note += 1
            continue
        if not _PLAIN_NUMERIC.fullmatch(line):
            break
        tokens.extend(_AMOUNT_TOKEN.findall(line))
        if len(tokens) > 3:
            return []
        if len(tokens) == 3:
            break
    if len(tokens) == 2:
        return tokens
    if len(tokens) == 3 and re.fullmatch(r"\d{1,2}", tokens[0]):
        return tokens[1:]
    return []



def _read_statement_rows(lines, kind, years, source, heading_index=0, diagnostic=None):
    expected = (
        {"total_liabilities", "total_equity", "current_assets", "current_liabilities"}
        if kind == "balance" else {"revenue", "operating_profit"}
    )
    current_year, previous_year = max(years), min(years)
    result = []
    for i in range(heading_index + 1, len(lines)):
        line = lines[i]
        if i > heading_index + 15 and re.fullmatch(
            r"(?:연결재무제표)?(?:에대한)?주석(?:사항)?", _compact(line)
        ):
            break
        field, remainder = _field_for_line(line)
        if field not in expected:
            continue
        if diagnostic is not None:
            diagnostic["label_rows"] += 1
            diagnostic["labels_by_field"][field] += 1
        values = _row_amounts(lines, i, remainder)
        if not values:
            if diagnostic is not None:
                diagnostic["unparsed_label_rows"] += 1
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
    diagnostic = {
        "documents": 0, "pages": 0, "nonempty_pages": 0,
        "keyword_pages": 0, "statement_pages": 0, "eligible_pages": 0,
        "matched_rows": 0, "label_rows": 0, "unparsed_label_rows": 0,
        "geometry_rows": 0, "geometry_pages_checked": 0,
        "dart_three_year_rows": 0,
        "labels_by_field": {field: 0 for field, _ in METRIC_FIELDS},
    }
    for document in (documents or []):
        if not isinstance(document, dict):
            continue
        diagnostic["documents"] += 1
        diagnostic["geometry_pages_checked"] += int(document.get("geometry_pages_checked") or 0)
        name = str(document.get("file_name") or "PDF")[:120]
        for page, text in _pages(document.get("text") or ""):
            diagnostic["pages"] += 1
            lines = [x.strip() for x in text.splitlines() if x.strip()]
            if not lines:
                continue
            diagnostic["nonempty_pages"] += 1
            if any(keyword in _compact(text) for keyword in (
                "재무상태표", "포괄손익계산서", "손익계산서"
            )):
                diagnostic["keyword_pages"] += 1
            statement = _statement(lines)
            if not statement:
                continue
            diagnostic["statement_pages"] += 1
            kind, basis, heading_index = statement
            if basis == "확인 필요":
                skipped["unknown_basis"] += 1
                continue
            header_lines = lines[heading_index:heading_index + 100]
            years = _years(header_lines)
            if not years:
                skipped["unknown_year"] += 1
                continue
            unit = _unit(header_lines)
            if not unit:
                skipped["unknown_unit"] += 1
                continue
            diagnostic["eligible_pages"] += 1
            group_key = (min(years), max(years), basis, unit, name)
            rows = _read_statement_rows(
                lines, kind, years, (name, page), heading_index, diagnostic
            )
            diagnostic["matched_rows"] += len(rows)
            for row in rows:
                group = grouped.setdefault(group_key, {})
                group.setdefault(row["field"], []).append(row)

        # DART statements often have three year columns and continue on the
        # next PDF page. Extract the latest two explicitly-labelled years.
        # Keep these provisional values in the existing review flow.
        for row in extract_three_year_statement_rows(
            document.get("text") or "", name
        ):
            key = (row["previous_year"], row["current_year"],
                   row["basis"], row["unit"], name)
            grouped.setdefault(key, {}).setdefault(row["field"], []).append({
                "field": row["field"],
                "previous": row["previous"],
                "current": row["current"],
                "source": (name, row["page"]),
                "method": "dart_three_year_columns",
            })
            diagnostic["dart_three_year_rows"] += 1

        # Geometry candidates were computed at upload from the original PDF.
        # Only match a clear basis/unit/year pair and preserve the original
        # document/page for the reviewer's manual source confirmation.
        for row in (document.get("geometry_rows") or []):
            if not isinstance(row, dict):
                continue
            field = row.get("field")
            if field not in dict(METRIC_FIELDS):
                continue
            basis, unit = row.get("basis"), row.get("unit")
            if basis not in ("연결", "별도") or unit not in ("원", "천원", "백만원"):
                continue
            try:
                older = int(row.get("previous_year"))
                newer = int(row.get("current_year"))
                if not (2000 <= older < newer <= date.today().year and newer - older == 1):
                    continue
                from analysis_modules.financial_integration import parse_financial_amount
                previous = row.get("previous")
                current = row.get("current")
                if parse_financial_amount(previous) is None or parse_financial_amount(current) is None:
                    continue
                page_num = int(row.get("page"))
                if page_num < 1:
                    continue
            except (TypeError, ValueError):
                continue
            grouping = (older, newer, basis, unit, name)
            grouped.setdefault(grouping, {}).setdefault(field, []).append({
                "field": field,
                "previous": str(previous),
                "current": str(current),
                "source": (name, page_num),
                "method": "pdf_word_coordinates",
            })
            diagnostic["geometry_rows"] += 1

    base = {
        "previous_year": None, "current_year": None,
        "basis": None, "unit": None, "values": {},
        "sources": {}, "warnings": [], "skipped": skipped,
        "diagnostic": diagnostic,
        "verified": False,
    }



    if not grouped:
        if diagnostic["documents"] == 0:
            message = "선택한 기업에 전달된 PDF 문서가 없습니다. ① 기업자료 업로드에서 파일을 등록해 주세요."
        elif diagnostic["nonempty_pages"] == 0:
            message = "PDF 텍스트가 비어 있습니다. 스캔 PDF이거나 추출된 텍스트가 저장되지 않았는지 확인해 주세요."
        elif diagnostic["statement_pages"] == 0:
            message = (
                "재무제표 본문 제목을 인식하지 못했습니다. 업로드한 PDF에 실제 연결재무상태표·"
                "연결포괄손익계산서 본문이 있는지 확인해 주세요. 사업계획서·IR 자료만으로는 "
                "재무 금액을 자동 추출할 수 없습니다."
            )
        elif diagnostic["eligible_pages"] > 0:
            message = (
                "회계연도·기준·단위를 확인한 재무제표는 있으나 "
                "전기·당기 금액 열을 읽지 못했습니다. "
                "① 기업자료 업로드에서 원본 PDF를 다시 올려 "
                "좌표 추출을 수행한 다음 진단 수치를 확인해 주세요."
            )
        elif sum(skipped.values()):
            message = "재무제표 제목은 찾았지만 연결/별도 기준, 2개년 연도 또는 금액 단위가 불명확해 자동 입력을 보류했습니다."
        else:
            message = "재무제표 본문에서 금액 열을 확인하지 못했습니다. 원본 PDF 표 형식을 확인해 주세요."
        base["warnings"].append(message)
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

    previous_year, current_year, basis, unit, source_file = chosen
    base.update({"previous_year": previous_year, "current_year": current_year,
                 "basis": basis, "unit": unit, "source_file": source_file})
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
