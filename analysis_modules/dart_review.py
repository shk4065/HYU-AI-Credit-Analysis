"""Associate a reviewer-confirmed B result with the precise DART draft.

Statuses are informative only. Never set confirmation automatically at DART
fetch or draft import; a separate B form checkbox and successful run are required.
"""
from decimal import Decimal, InvalidOperation
import hashlib
import json

from analysis_modules.financial_integration import METRIC_FIELDS


def fingerprint(value):
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()


def payload_matches_dart(payload, draft):
    """Exact numbers and two fiscal years must match the viewed DART candidate."""
    if not isinstance(payload, dict) or not isinstance(draft, dict):
        return False
    if str(payload.get("unit")) != str(draft.get("unit")):
        return False
    year_records = payload.get("financials") or []
    if len(year_records) != 2:
        return False
    try:
        if [int(row["year"]) for row in year_records] != [
            int(draft["previous_year"]), int(draft["current_year"])
        ]:
            return False
    except (KeyError, TypeError, ValueError):
        return False

    found = 0
    for field, _ in METRIC_FIELDS:
        source = (draft.get("values") or {}).get(field) or {}
        for row, key in zip(year_records, ("previous", "current")):
            raw = source.get(key)
            if raw is None or str(raw).strip() == "":
                continue
            found += 1
            try:
                expected = Decimal(str(raw).replace(",", ""))
                actual = Decimal(str(row.get(field)))
            except (InvalidOperation, TypeError, ValueError):
                return False
            if not (actual.is_finite() and expected.is_finite() and actual == expected):
                return False
    return found > 0


def is_dart_review_complete(confirmation, draft, b_result, scope):
    return bool(
        isinstance(confirmation, dict)
        and isinstance(b_result, dict)
        and b_result.get("status") == "success"
        and str(b_result.get("company_scope", "")) == str(scope)
        and confirmation.get("draft_fingerprint") == fingerprint(draft)
        and confirmation.get("b_fingerprint") == fingerprint(b_result)
    )
