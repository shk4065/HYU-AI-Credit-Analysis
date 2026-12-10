"""Read-only bundled DART-derived listed-company index for instant UI search.

The published crosswalk is independently compiled from Open DART and KRX
records. This is a dated snapshot, NOT verified current company.json data.
Only corp_code, company name, ticker, and market are included.
"""
from functools import lru_cache
from pathlib import Path
import re

from analysis_modules.dart_api import search_corporations

FILE = Path(__file__).resolve().parents[1] / "data" / "dart_listed_2026_12_07.psv"
SOURCE = "https://github.com/pon00050/kr-company-registry/blob/main/data/dist/kr_corp_ids.csv"
AS_OF = "2026-12-07"


@lru_cache(maxsize=1)
def bundled_directory():
    records = []
    seen = set()
    with FILE.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#") or line.startswith("corp_code|"):
                continue
            parts = line.split("|")
            if len(parts) != 4:
                continue
            code, name, stock, market = parts
            if not re.fullmatch(r"\d{8}", code) or not name or code in seen:
                continue
            seen.add(code)
            records.append({"corp_code": code, "corp_name": name,
                            "stock_code": stock, "market": market})
    return records


def search_bundled(query):
    """Quick candidate discovery; all results are explicitly unverified."""
    from analysis_modules.dart_company_profile import normalized_corp_name
    query = str(query or "").strip()
    if re.fullmatch(r"[0-9A-Za-z]{6}", query):
        by_ticker = [row for row in bundled_directory() if row["stock_code"] == query.upper()]
        if by_ticker:
            return by_ticker
    if normalized_corp_name(query) == "에이치엘만도":
        # The dated listed index stores the exchange short name.
        return [row for row in bundled_directory() if row["corp_code"] == "01042775"
                and row["stock_code"] == "204320"
                and normalized_corp_name(row["corp_name"]) == "에이치엘만도"]
    return search_corporations(bundled_directory(), query)
