"""Human-readable financial amounts for display ONLY.

Never round or rescale the raw financial input used by B's calculator.
All arithmetic uses Decimal, so large KRW figures stay exact.
"""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re

UNIT_TO_WON = {"원": Decimal("1"), "천원": Decimal("1000"), "백만원": Decimal("1000000")}


def _number(raw):
    if raw is None:
        return None
    if isinstance(raw, bool):
        return None
    text = str(raw).strip()
    if not text or text in ("-", "—", "확인 필요"):
        return None
    if text.startswith("(") and text.endswith(")"):
        text = "-" + text[1:-1]
    text = re.sub(r"[,\\s]", "", text)
    if not re.fullmatch(r"-?(?:\\d+)(?:\\.\\d+)?", text):
        return None
    try:
        number = Decimal(text)
        return number if number.is_finite() else None
    except InvalidOperation:
        return None


def format_input_number(raw):
    """Add thousands separators without changing the submitted number."""
    value = _number(raw)
    if value is None:
        return "" if raw is None else str(raw)
    return format(value, ",f").rstrip("0").rstrip(".") if "." in format(value, "f") else f"{value:,}"


def exact_amount(raw, unit="원"):
    """Show the actual original unit and amount, with comma separators."""
    val = _number(raw)
    if val is None:
        return "확인 필요"
    if unit not in UNIT_TO_WON:
        return "단위 확인 필요"
    return f"{format_input_number(raw)}{unit}"


def compact_amount(raw, unit="원"):
    """E.g. 162349945455 KRW -> '약 1,623.5억 원' (never used to compute ratios)."""
    val = _number(raw)
    if val is None:
        return "확인 필요"
    multiple = UNIT_TO_WON.get(unit)
    if multiple is None:
        return "단위 확인 필요"
    won = val * multiple
    absolute = abs(won)
    if absolute >= Decimal("1000000000000"):
        scale, suffix, precision = Decimal("1000000000000"), "조 원", Decimal("0.01")
    elif absolute >= Decimal("100000000"):
        scale, suffix, precision = Decimal("100000000"), "억 원", Decimal("0.1")
    elif absolute >= Decimal("10000"):
        scale, suffix, precision = Decimal("10000"), "만 원", Decimal("0.1")
    else:
        return exact_amount(won, "원")
    shown = (won / scale).quantize(precision, rounding=ROUND_HALF_UP)
    approx = shown * scale != won
    number = f"{shown:,.{abs(precision.as_tuple().exponent)}f}"
    number = number.rstrip("0").rstrip(".") if "." in number else number
    return ("약 " if approx else "") + number + suffix
