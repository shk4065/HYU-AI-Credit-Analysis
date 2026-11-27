"""Validated input adapter for B team's financial analysis module.

PDF-extracted numeric candidates are *not* treated as verified values.
This module only prepares manually reviewed, consistent-year financial data.
"""
import re
from datetime import date
from decimal import Decimal, InvalidOperation

from analysis_modules.financial_analysis import analyze_financials


METRIC_FIELDS = (
    ("revenue", "매출액"),
    ("operating_profit", "영업이익"),
    ("total_liabilities", "부채총계"),
    ("total_equity", "자본총계"),
    ("current_assets", "유동자산"),
    ("current_liabilities", "유동부채"),
)
UNITS = ("원", "천원", "백만원")
_AMOUNT = re.compile(r"^-?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?$")


def parse_financial_amount(raw):
    """Read a non-scientific accounting value, preserving blank as unknown."""
    text = str(raw or "").strip()
    if not text:
        return None
    # Financial PDFs sometimes indicate negative amounts with parentheses.
    if text.startswith("(") and text.endswith(")"):
        text = "-" + text[1:-1].strip()
    text = text.replace(" ", "")
    if not _AMOUNT.fullmatch(text):
        raise ValueError(f"유효하지 않은 금액 형식: {str(raw)[:45]} (예: -1,200)")
    try:
        value = Decimal(text.replace(",", ""))
    except InvalidOperation as exc:
        raise ValueError("금액을 숫자로 변환할 수 없습니다.") from exc
    if not value.is_finite() or abs(value) > Decimal("1e18"):
        raise ValueError("허용 범위를 벗어난 금액입니다.")
    return int(value) if value == value.to_integral_value() else float(value)


def build_financial_payload(*, company_id, company_name, previous_year,
                            current_year, unit, previous_values, current_values):
    """Validate two distinct historical years and a common reporting unit."""
    try:
        older, newer = int(previous_year), int(current_year)
    except (TypeError, ValueError) as exc:
        raise ValueError("전기와 당기 연도를 확인해 주세요.") from exc
    if not (1900 <= older < newer <= date.today().year):
        raise ValueError("전기는 당기보다 앞선 연도여야 하며 미래 연도는 사용할 수 없습니다.")
    if unit not in UNITS:
        raise ValueError("두 회계연도의 단위를 하나로 통일해 주세요.")

    financials = []
    for year, source in ((older, previous_values), (newer, current_values)):
        record = {"year": year}
        for field, label in METRIC_FIELDS:
            try:
                record[field] = parse_financial_amount(source.get(field, ""))
            except ValueError as exc:
                raise ValueError(f"{year}년 {label}: {exc}") from exc
        financials.append(record)
    if not any(record[field] is not None
               for record in financials for field, _ in METRIC_FIELDS):
        raise ValueError("원본과 대조한 재무 수치를 하나 이상 입력해 주세요.")
    return {
        "company_id": str(company_id),
        "company_name": str(company_name or ""),
        "currency": "KRW",
        "unit": unit,
        "financials": financials,
    }


def run_confirmed_financial_analysis(payload):
    """Invoke B's own analyzer, rejecting empty or invalid calculations."""
    result = analyze_financials(payload)
    if not isinstance(result, dict) or result.get("status") != "success":
        errors = result.get("errors", []) if isinstance(result, dict) else []
        raise ValueError("; ".join(map(str, errors)) or "재무분석을 완료하지 못했습니다.")
    indicators = result.get("indicators", {})
    if not isinstance(indicators, dict) or not any(
        value is not None for value in indicators.values()
    ):
        raise ValueError("재무비율을 계산할 자료가 부족합니다. 매출액·영업이익 등 필요한 수치를 확인해 주세요.")
    result["company_scope"] = payload["company_id"]
    result["source"] = "user_reviewed_financial_values"
    result["unit"] = payload["unit"]
    result["currency"] = "KRW"
    result["financial_years"] = [x["year"] for x in payload["financials"]]
    return result
