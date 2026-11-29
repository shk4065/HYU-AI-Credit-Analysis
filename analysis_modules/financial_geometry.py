"""Layout-aware PDF financial table extraction for *unverified* review drafts.

The legacy PyMuPDF text representation can list account names in one block
and amount columns in separate blocks. This module uses PDF word coordinates
to associate numeric columns with a financial row, but only when explicit
two-year column headers can be positioned unambiguously.

Nothing here writes data or confirms extracted financial amounts.
"""
import re

from analysis_modules.financial_autofill import (
    _compact, _field_for_line, _statement, _years, _unit, _NOTE_ONLY,
)
from analysis_modules.financial_integration import METRIC_FIELDS, parse_financial_amount

_YEAR_RE = re.compile(r"(?<!\d)(20\d{2})(?!\d)")
_AMOUNT_RE = re.compile(r"^-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?$|^\(\s*\d[\d,]*(?:\.\d+)?\s*\)$")


def _rows_from_words(words, tolerance=3.3):
    """Group words by vertical text baseline, independent of PDF block order."""
    data = []
    for w in words:
        if len(w) < 5:
            continue
        try:
            x0, y0, x1, y1 = map(float, w[:4])
        except (ValueError, TypeError):
            continue
        if x1 <= x0 or y1 <= y0:
            continue
        txt = str(w[4]).strip()
        if txt:
            data.append({"x0": x0, "x1": x1, "ymid": (y0 + y1) / 2, "text": txt})
    data.sort(key=lambda w: (w["ymid"], w["x0"]))
    rows = []
    for word in data:
        if not rows or word["ymid"] - rows[-1]["ymid"] > tolerance:
            rows.append({"ymid": word["ymid"], "words": [word]})
        else:
            rows[-1]["words"].append(word)
            rows[-1]["ymid"] = sum(item["ymid"] for item in rows[-1]["words"]) / len(rows[-1]["words"])
    for row in rows:
        row["words"].sort(key=lambda w: w["x0"])
    return rows


def _label_from_row(row):
    words = row["words"]
    line = " ".join(w["text"] for w in words)
    field, _ = _field_for_line(line)
    if field is None:
        return None
    # Labels should start on the left side of the page, not in a note column.
    if words[0]["x0"] > 300:
        return None
    return field


def _header_year_positions(rows, first_label_index, years):
    """Infer the left-to-right fiscal-year column order from printed year tokens.

    A stacked heading (same x-position for both years) is ambiguous and
    intentionally rejected; no column assignment is guessed.
    """
    year_x = {year: [] for year in years}
    for row in rows[:first_label_index]:
        for word in row["words"]:
            found = _YEAR_RE.search(word["text"])
            if found:
                year = int(found.group(1))
                if year in year_x:
                    year_x[year].append((row["ymid"], (word["x0"] + word["x1"]) / 2))
    if any(not year_x[year] for year in years):
        return None
    # The last heading mention should be closest to the financial table.
    anchors = {year: sorted(year_x[year], reverse=True)[0][1] for year in years}
    left, right = sorted(years, key=lambda year: anchors[year])
    if anchors[right] - anchors[left] < 28:
        return None
    return [(left, anchors[left]), (right, anchors[right])]


def _financial_cells(row):
    """Extract two amounts at distinct horizontal positions, excluding notes."""
    words = row["words"]
    number_words = []
    for w in words:
        raw = w["text"].replace("−", "-")
        if _AMOUNT_RE.fullmatch(raw):
            number_words.append({**w, "value": raw})

    if len(number_words) == 3:
        # Short leftmost note index can precede two amount columns.
        first = number_words[0]
        if re.fullmatch(r"\d{1,2}", first["value"]) and (
            number_words[1]["x0"] - first["x0"] > 25
        ):
            number_words = number_words[1:]

    if len(number_words) != 2:
        return None
    a, b = sorted(number_words, key=lambda w: w["x0"])
    if b["x0"] - a["x0"] < 25:
        return None
    try:
        parse_financial_amount(a["value"])
        parse_financial_amount(b["value"])
    except ValueError:
        return None
    return (a, b)


def extract_geometry_rows_from_page(page, page_text, *, file_name, page_number):
    """Return candidate amounts with their PDF source, or an empty list.

    No need to open/save raw PDFs later: only the small derived candidate
    dictionary is retained in the Streamlit session.
    """
    lines = [line.strip() for line in page_text.splitlines() if line.strip()]
    statement = _statement(lines)
    if not statement:
        return []
    kind, basis, heading_index = statement
    if basis not in ("연결", "별도"):
        return []
    years = _years(lines[heading_index:heading_index + 100])
    unit = _unit(lines[heading_index:heading_index + 100])
    if not years or unit not in ("원", "천원", "백만원"):
        return []

    words = page.get_text("words", sort=False)
    rows = _rows_from_words(words)
    labels = [(i, _label_from_row(row)) for i, row in enumerate(rows)]
    labels = [(i, f) for i, f in labels if f]
    if not labels:
        return []

    expected = (
        {"total_liabilities", "total_equity", "current_assets", "current_liabilities"}
        if kind == "balance" else {"revenue", "operating_profit"}
    )
    labels = [(i, f) for i, f in labels if f in expected]
    if not labels:
        return []
    anchors = _header_year_positions(rows, labels[0][0], years)
    if anchors is None:
        return []

    result = []
    for row_index, field in labels:
        cells = _financial_cells(rows[row_index])
        if not cells:
            continue
        # The two-year header and amount columns must align spatially.
        (left_year, left_x), (right_year, right_x) = anchors
        left_cell, right_cell = cells
        left_center = (left_cell["x0"] + left_cell["x1"]) / 2
        right_center = (right_cell["x0"] + right_cell["x1"]) / 2
        if abs(left_center - left_x) > 95 or abs(right_center - right_x) > 95:
            continue
        amounts = {left_year: left_cell["value"], right_year: right_cell["value"]}
        result.append({
            "field": field,
            "previous_year": min(years),
            "current_year": max(years),
            "previous": amounts[min(years)],
            "current": amounts[max(years)],
            "basis": basis,
            "unit": unit,
            "page": int(page_number),
            "file": str(file_name)[:120],
            "method": "pdf_word_coordinates",
        })
    return result


def extract_geometry_rows_from_document(pdf, pages, file_name):
    """Use already identified statement keyword pages; avoid full 794-page rescan."""
    found = []
    for page_number, page_text in pages:
        try:
            page = pdf[page_number - 1]
            found.extend(extract_geometry_rows_from_page(
                page, page_text, file_name=file_name, page_number=page_number
            ))
        except (IndexError, ValueError, TypeError):
            continue
    return found
