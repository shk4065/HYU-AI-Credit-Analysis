"""Parse DART employee table totals from PyMuPDF text (one row or columnwise)."""
from datetime import date
import re

STAFF_HEADING = re.compile(
    r"(?m)^[ \t]*(?:[가-힣]|\d+)\.[ \t]*직원[ \t]*(?:등[ \t]*)?현황[ \t]*$"
)
STAFF_DATE = re.compile(
    r"기\s*준\s*일\s*[:：]\s*(20\d{2})년\s*(\d{1,2})월\s*(\d{1,2})일"
)
STAFF_COLUMNS = re.compile(r"직[ \t]*원[ \t]*수")
STAFF_TOTAL = re.compile(
    r"(?m)^[ \t]*합[ \t]*계[ \t]*(?:\n|[ \t]+)(?=[ \t]*(?:\d|[-–—]))"
)
STAFF_ROW_VALUES = re.compile(
    r"(?s)^\s*((?:(?:\d[\d,]*|[-–—])\s+){5}\d{1,2}\.\d+)(?=\s|$)"
)


def dated_staff_rows(pdf_text):
    """Return (YYYY-MM-DD, count|None) for DART employee tables.

    Actual PyMuPDF output frequently splits the reference date and every
    row cell onto separate lines, and puts later section headings before
    the real staff table. Use the nearest reference date preceding the
    '직 원 수' staff column and validate the numeric '합 계' row.
    """
    rows = []
    for heading in STAFF_HEADING.finditer(pdf_text or ""):
        section = pdf_text[heading.end():heading.end() + 9000]
        column = STAFF_COLUMNS.search(section[:3500])
        if not column:
            continue
        dates = list(STAFF_DATE.finditer(section[:column.start()]))
        if not dates:
            continue
        try:
            asof = date(*map(int, dates[-1].groups())).isoformat()
        except ValueError:
            continue

        numbers = set()
        block = section[column.end():column.end() + 2400]
        for total in STAFF_TOTAL.finditer(block):
            match = STAFF_ROW_VALUES.match(block[total.end():total.end() + 170])
            if not match:
                continue
            parts = match.group(1).split()
            cols = [
                0 if value in "-–—" else int(value.replace(",", ""))
                for value in parts[:5]
            ]
            regular, _, fixed_term, parttime, headcount = cols
            # DART reporting layouts differ in whether an additional
            # part-time entry contributes to the total (e.g. Lunit 2023).
            if (
                1 <= regular <= headcount <= 1_000_000
                and headcount in (
                    regular + fixed_term,
                    regular + fixed_term + parttime,
                )
            ):
                numbers.add(headcount)

        # Distinguish no readable total and conflicting totals from success.
        rows.append((asof, next(iter(numbers)) if len(numbers) == 1 else None))
    return rows
