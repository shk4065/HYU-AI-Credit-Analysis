"""Parse DART employee table totals from PyMuPDF text (one row or columnwise)."""
from datetime import date
import re

STAFF_HEADING = re.compile(
    r"(?m)^[ \t]*(?:[\(\[]?(?:[가-힣]|\d+)[\)\]\.]\s*)?직원\s*(?:등\s*)?현황.*$"
)
STAFF_DATE = re.compile(
    r"기\s*준\s*일\s*[:：]?\s*(20\d{2})[년.\-/]\s*(\d{1,2})[월.\-/]\s*(\d{1,2})일?"
)
STAFF_COLUMNS = re.compile(r"직\s*원\s*수")
STAFF_TOTAL = re.compile(
    r"(?m)^[ \t]*(?:합|총)\s*계[ \t]*(?:\n|[ \t]+)"
)


def _parse_int(token: str) -> int | None:
    token = token.strip()
    if token in ("-", "–", "—", "―"):
        return 0
    if re.fullmatch(r"\d{1,3}(?:,\d{3})*|\d+", token):
        return int(token.replace(",", ""))
    return None


def _extract_headcount_from_total_block(snippet: str) -> int | None:
    """'합 계' 이후에 나오는 숫자열에서 총 직원 수(합계)를 유연하게 추출한다."""
    tokens = snippet.split()[:15]
    nums: list[int] = []

    for tok in tokens:
        if re.search(r"\.\d+|년|개월|원", tok):
            break
        val = _parse_int(tok)
        if val is None:
            if nums:
                break
            continue
        nums.append(val)
        if len(nums) >= 6:
            break

    if len(nums) < 3:
        return None

    # 표준 DART 5열 구조 [정규직, (단시간), 기간제, (단시간), 합계]
    if len(nums) >= 5:
        regular, _, fixed_term, parttime, headcount = nums[:5]
        if (
            1 <= regular <= headcount <= 1_000_000
            and headcount in (
                regular + fixed_term,
                regular + fixed_term + parttime,
            )
        ):
            return headcount

    # 3열/4열 구조 [정규직, 기간제, (단시간), 합계]
    for k in (3, 4):
        if len(nums) >= k:
            sub = nums[:k]
            candidate_total = sub[-1]
            parts_sum = sum(sub[:-1])
            if 1 <= candidate_total <= 1_000_000 and candidate_total == parts_sum:
                return candidate_total

    return None


def dated_staff_rows(pdf_text):
    """Return (YYYY-MM-DD, count|None) for DART employee tables."""
    rows = []
    if not pdf_text:
        return rows

    for heading in STAFF_HEADING.finditer(pdf_text):
        section = pdf_text[heading.end():heading.end() + 15000]
        column = STAFF_COLUMNS.search(section[:5000])
        if not column:
            continue

        dates = list(STAFF_DATE.finditer(section[:column.start()]))
        if not dates:
            dates = list(STAFF_DATE.finditer(section[:column.end() + 500]))
        if not dates:
            continue

        try:
            asof = date(*map(int, dates[-1].groups())).isoformat()
        except ValueError:
            continue

        numbers = set()
        block = section[column.end():column.end() + 4000]
        for total in STAFF_TOTAL.finditer(block):
            headcount = _extract_headcount_from_total_block(
                block[total.end():total.end() + 250]
            )
            if headcount is not None:
                numbers.add(headcount)

        rows.append((asof, next(iter(numbers)) if len(numbers) == 1 else None))

    return rows
