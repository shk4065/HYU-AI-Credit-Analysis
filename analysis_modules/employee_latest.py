"""Pick staff totals from the latest *employee table reporting date*.

DART report submission dates are not financial years. Parse PDF text using
the shared multiline staff-table parser, not a first-encountered headcount.
"""
from analysis_modules.staff_table_extractor import (
    STAFF_HEADING as EMPLOYEE_HEADING,
    STAFF_DATE as REFERENCE_DATE,
    dated_staff_rows,
)


def employee_reference_date(text):
    """Most recent dated staff table with a staff-count header."""
    dates = [asof for asof, _ in dated_staff_rows(text or "")]
    return max(dates) if dates else None


def choose_latest_employee(doc_profiles):
    """Choose latest dated employee count from several uploaded documents.

    A later unreadable or contradictory dated staff table blocks falling back
    to a stale year. Undated independent profile counts are provisional only.
    """
    rows = []
    for document, profile in doc_profiles:
        if not isinstance(document, dict) or not isinstance(profile, dict):
            continue
        filename = str(document.get("file_name") or "")
        dated = dated_staff_rows(document.get("text") or "")
        if dated:
            newest = max(asof for asof, _ in dated)
            candidates = [count for asof, count in dated if asof == newest]
            count = (
                str(candidates[0]) if candidates
                and all(value is not None for value in candidates)
                and len(set(candidates)) == 1 else None
            )
            rows.append({
                "source_file": filename,
                "reference_date": newest,
                "count": count,
            })
        else:
            raw = str(profile.get("employee_count") or "").replace(",", "").strip()
            if raw.isdigit() and int(raw) > 0:
                rows.append({
                    "source_file": filename,
                    "reference_date": None,
                    "count": raw,
                })

    dated = [row for row in rows if row["reference_date"]]
    if dated:
        newest = max(item["reference_date"] for item in dated)
        newest_rows = [item for item in dated if item["reference_date"] == newest]
        values = {item["count"] for item in newest_rows if item["count"]}
        if len(values) != 1 or any(not item["count"] for item in newest_rows):
            return {"status": "ambiguous", "count": None,
                    "reference_date": newest, "source_file": None}
        value = values.pop()
        matching = next(item for item in newest_rows if item["count"] == value)
        return {"status": "selected", "count": value, "reference_date": newest,
                "source_file": matching["source_file"]}

    undated = [row for row in rows if row["count"]]
    values = {row["count"] for row in undated}
    if len(values) == 1:
        item = undated[0]
        return {"status": "selected_undated", "count": item["count"],
                "reference_date": None, "source_file": item["source_file"]}
    return {"status": "ambiguous" if values else "not_found", "count": None,
            "reference_date": None, "source_file": None}
