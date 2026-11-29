"""Pick employee counts from the latest *employee table reference date*.

DART PDF filenames carry filing dates, not necessarily fiscal years.
An annual report filed in 2024 can describe 2023 employees, while a
2025-filed annual report covers 2024. Finance/C document choice is
independent of the A-team basic company profile form.
"""
import re

EMPLOYEE_HEADING = re.compile(
    r"(?m)^[ \t]*(?:[가-힣]|\d+)\.[ \t]*직원[ \t]*(?:등[ \t]*)?현황[ \t]*$"
)
REFERENCE_DATE = re.compile(
    r"기\s*준\s*일[ \t]*[:：][ \t]*(20\d{2})년[ \t]*(\d{1,2})월[ \t]*(\d{1,2})일"
)


def employee_reference_date(text):
    """Return ISO date only when explicitly near an employee-table title."""
    dated = []
    for heading in EMPLOYEE_HEADING.finditer(text or ""):
        match = REFERENCE_DATE.search((text or "")[heading.end():heading.end() + 1300])
        if match:
            year, month, day = map(int, match.groups())
            if 1 <= month <= 12 and 1 <= day <= 31:
                dated.append(f"{year:04d}-{month:02d}-{day:02d}")
    return max(dated) if dated else None


def choose_latest_employee(doc_profiles):
    """Select latest dated employee headcount across independently parsed PDFs.

    doc_profiles: iterable of (document dict, profile dict).
    A more recent staff table with unreadable numbers blocks stale older data.
    Different values for the same reference date remain unresolved.
    Undated values can be selected only if all such values agree.
    """
    rows = []
    for document, profile in doc_profiles:
        if not isinstance(document, dict) or not isinstance(profile, dict):
            continue
        filename = str(document.get("file_name") or "")
        asof = employee_reference_date(document.get("text") or "")
        raw_count = str(profile.get("employee_count") or "").replace(",", "").strip()
        count = raw_count if raw_count.isdigit() and int(raw_count) > 0 else None
        if asof or count:
            rows.append({"source_file": filename, "reference_date": asof, "count": count})

    dated = [item for item in rows if item["reference_date"]]
    if dated:
        newest = max(item["reference_date"] for item in dated)
        newest_rows = [item for item in dated if item["reference_date"] == newest]
        values = {item["count"] for item in newest_rows if item["count"]}
        if len(values) != 1 or any(not item["count"] for item in newest_rows):
            return {"status": "ambiguous", "count": None, "reference_date": newest,
                    "source_file": None}
        value = values.pop()
        matching = next(item for item in newest_rows if item["count"] == value)
        return {"status": "selected", "count": value, "reference_date": newest,
                "source_file": matching["source_file"]}

    undated = [item for item in rows if item["count"]]
    values = {item["count"] for item in undated}
    if len(values) == 1:
        item = undated[0]
        return {"status": "selected_undated", "count": item["count"],
                "reference_date": None, "source_file": item["source_file"]}
    return {"status": "ambiguous" if values else "not_found", "count": None,
            "reference_date": None, "source_file": None}
