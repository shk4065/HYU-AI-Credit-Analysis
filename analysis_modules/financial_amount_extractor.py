
import re


def parse_financial_amount(value: str) -> int | None:
    """재무제표의 금액 문자열을 정수로 변환합니다."""

    if value is None:
        return None

    text = str(value).strip().replace(",", "").replace(" ", "")

    if text in {"", "-", "—", "–"}:
        return None

    # 괄호로 표시된 금액은 음수로 처리합니다.
    if re.fullmatch(r"\(\d+\)", text):
        return -int(text[1:-1])

    # 일반 양수와 음수를 처리합니다.
    if re.fullmatch(r"[+-]?\d+", text):
        return int(text)

    return None
