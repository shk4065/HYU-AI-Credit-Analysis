"""Safe, minimal patch for user-edited saved company basics.

This module has no Streamlit/Supabase imports. It never touches stored PDF
texts or B/C/inspection results, and never allows changing ownership or IDs.
"""

PROFILE_FIELDS = (
    "company_name", "industry", "establishment_date", "employee_count",
    "business_registration_number", "industry_code", "industry_name",
)

MAX_LENGTHS = {
    "company_name": 200,
    "industry": 400,
    "establishment_date": 100,
    "business_registration_number": 10,
    "industry_code": 32,
    "industry_name": 200,
}


def normalize_profile_value(field, value):
    """Normalize only explicit, editable company fields."""
    if field not in PROFILE_FIELDS:
        raise ValueError("수정할 수 없는 기업정보 항목입니다.")
    text = str(value).strip() if value is not None else ""
    if field == "business_registration_number":
        digits = "".join(char for char in text if char.isdigit())
        # Accept hyphens/spaces for readability but do not silently
        # reinterpret arbitrary letters as a registration number.
        if any(not (char.isdigit() or char in " -") for char in text):
            raise ValueError("사업자등록번호에는 숫자와 하이픈만 사용할 수 있습니다.")
        if digits and len(digits) != 10:
            raise ValueError("사업자등록번호는 숫자 10자리여야 합니다.")
        return digits or None
    if field == "employee_count":
        digits = text.replace(",", "")
        if digits and (not digits.isdecimal() or int(digits) > 1_000_000):
            raise ValueError("직원 수는 0~1,000,000 사이의 정수로 입력해 주세요.")
        return str(int(digits)) if digits else None
    if field == "company_name":
        if not text:
            raise ValueError("기업명은 비워 둘 수 없습니다.")
    if text and len(text) > MAX_LENGTHS.get(field, 100):
        raise ValueError(f"{field} 항목이 허용 길이를 초과했습니다.")
    return text or None


def prepare_company_profile_patch(original, proposed):
    """Return only changed columns; no hidden DB columns can be changed."""
    if set(proposed) != set(PROFILE_FIELDS):
        raise ValueError("기업 기본정보 항목 구성이 올바르지 않습니다.")
    patch = {}
    for key in PROFILE_FIELDS:
        new = normalize_profile_value(key, proposed[key])
        old = normalize_profile_value(key, original.get(key))
        if new != old:
            patch[key] = new
    return patch


def has_edit_conflict(original, latest, changed_fields):
    """Prevent overwriting a third-party change made while the form was open."""
    return any(
        normalize_profile_value(field, original.get(field))
        != normalize_profile_value(field, latest.get(field))
        for field in changed_fields
    )
