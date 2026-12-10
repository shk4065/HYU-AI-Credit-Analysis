"""Read-only official DART company basics for guest-company sessions.

Company overview (company.json) supplies establishment date and industry code.
Annual employee status (empSttus.json) supplies as-of dated headcounts.
Never guess a missing industry label or combine ambiguous employee subtotal rows.
All results are provisional public filing metadata; nothing is written to DB.
"""
import csv
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
import re
import unicodedata

from analysis_modules.dart_api import DartError, _json


_CORP_CODE = re.compile(r"^\d{8}$")
_EMPLOYEE_TOTAL = frozenset(("합계", "총계", "전체", "계"))
_KNOWN_KSIC_CLASS = {
    "2611": "전자집적회로 제조업",
}


DART_PROFILE_VERSION = "2026-12-10-ksic-parent-v3"
# Verified crosswalk: 2025 annual report (KRX 20260318005480) legal
# name, bundled DART/KRX crosswalk 2026-12-07, ticker 204320.
# Never apply a general English-to-Korean transliteration or fuzzy match.
_LISTED_NAME_ALIASES = {"hl만도": "에이치엘만도"}
_LISTED_IDENTITIES = {"에이치엘만도": ("01042775", "204320")}


def normalized_corp_name(name):
    raw = unicodedata.normalize("NFKC", str(name or ""))
    stripped = re.sub(r"주식회사|㈜|\(주\)", "", raw, flags=re.I)
    key = re.sub(r"[^가-힣a-z0-9]", "", stripped.lower())
    return _LISTED_NAME_ALIASES.get(key, key)


@lru_cache(maxsize=1)
def _ksic_labels():
    """Exact KSIC revision 11 codes; never infer a child from a parent."""
    directory = Path(__file__).resolve().parents[1] / "data"
    labels = {}
    for filename, pattern in (("ksic11_parent.csv", r"\d{3,4}"),
                              ("ksic11_5digit.csv", r"\d{5}")):
        path = directory / filename
        if not path.is_file():
            continue
        with path.open("r", encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                code = row.get("코드", "").strip()
                name = row.get("분류명", "").strip()
                if re.fullmatch(pattern, code) and name:
                    labels[code] = name
    return labels


def readable_industry(code):
    code = str(code or "").strip()
    if not re.fullmatch(r"\d{3,5}", code):
        return ""
    name = _ksic_labels().get(code) or _KNOWN_KSIC_CLASS.get(code)
    if name:
        return f"{name} (업종코드 {code})"
    return f"DART 업종코드 {code}"


def display_industry_fields(info):
    """Read-only enrichment of blank/code-only labels; preserve manual names."""
    result = dict(info or {})
    code = str(result.get("industry_code") or "").strip()
    fields = ("industry", "industry_name")
    placeholders = {}
    for field in fields:
        value = str(result.get(field) or "").strip()
        match = re.fullmatch(r"DART 업종코드\s+(\d{3,5})", value)
        if match:
            placeholders[field] = match.group(1)
    codes = set(placeholders.values())
    if code:
        codes.add(code)
    if len(codes) != 1:
        return result
    code = next(iter(codes))
    name = _ksic_labels().get(code) or _KNOWN_KSIC_CLASS.get(code)
    if not name:
        return result
    result["industry_code"] = code
    for field in fields:
        value = str(result.get(field) or "").strip()
        if not value or field in placeholders:
            result[field] = readable_industry(code)
    return result


def _date_string(raw):
    raw = str(raw or "").strip().replace("-", "")
    if not re.fullmatch(r"\d{8}", raw):
        return ""
    try:
        parsed = datetime.strptime(raw, "%Y%m%d").date()
    except ValueError:
        return ""
    if parsed > date.today():
        return ""
    return parsed.strftime("%Y-%m-%d")


def parse_company_overview(data, corp_code, corp_name, *, expected_stock_code=None):
    """Never assign another company's overview or an invalid DART date."""
    if not isinstance(data, dict):
        raise DartError("기업개황 응답 형식을 확인하지 못했습니다.")
    if data.get("status") != "000":
        raise DartError("기업개황 정보 조회가 완료되지 않았습니다.")
    requested_code = str(corp_code or "").strip()
    if not _CORP_CODE.fullmatch(requested_code):
        raise DartError("DART 기업 고유번호가 올바르지 않습니다.")
    if data.get("corp_code") and str(data["corp_code"]).strip() != requested_code:
        raise DartError("기업개황 고유번호가 선택한 기업과 다릅니다.")
    legal_name = str(data.get("corp_name") or "").strip()
    stock_name = str(data.get("stock_name") or "").strip()
    selected_name = str(corp_name or "").strip()
    normalized = normalized_corp_name(selected_name)
    legal_key = normalized_corp_name(legal_name)
    stock_key = normalized_corp_name(stock_name)
    stock = str(data.get("stock_code") or "").strip()
    expected = str(expected_stock_code or "").strip()
    listed = bool(re.fullmatch(r"[0-9A-Z]{6}", stock))
    if expected and (not re.fullmatch(r"[0-9A-Z]{6}", expected) or stock != expected):
        raise DartError("기업개황 종목코드가 선택한 기업과 다릅니다.")
    # Official company.json exposes both legal and exchange/short name.
    # For a dated directory candidate with a valid ticker, a matched
    # requested corp code + returned ticker also supports a renamed issuer.
    # Without that evidence, never accept an arbitrary approximate name.
    official_match = normalized in {legal_key, stock_key} if listed else normalized == legal_key
    matched_listing = bool(expected and listed and expected == stock)
    if not normalized or not legal_key or not (official_match or matched_listing):
        raise DartError("기업개황의 회사명이 선택한 DART 기업과 다릅니다.")
    identity = _LISTED_IDENTITIES.get(normalized) or _LISTED_IDENTITIES.get(legal_key)
    if identity and (requested_code, stock) != identity:
        raise DartError("기업개황 고유번호 또는 종목코드가 확인된 법인과 다릅니다.")
    # Only names authenticated in this request; never create global aliases
    # from arbitrary user-entered names or approximate matches.
    verified_names = list(dict.fromkeys(n for n in (selected_name, legal_name, stock_name if listed else "") if n))
    industry_code = str(data.get("induty_code") or "").strip()
    if not re.fullmatch(r"\d{3,5}", industry_code):
        industry_code = ""
    return {
        "company_name": corp_name,
        "official_company_name": legal_name,
        "official_stock_name": stock_name,
        "verified_stock_code": stock,
        "verified_names": verified_names,
        "industry": readable_industry(industry_code),
        "industry_code": industry_code or None,
        "industry_name": readable_industry(industry_code) or None,
        "establishment_date": _date_string(data.get("est_dt")),
        "source_corp_code": corp_code,
        "basic_source": "Open DART 기업개황 (company.json)",
    }


def verified_company_name_matches(identity, name):
    """Use only server-verified names attached to this company scope."""
    if not isinstance(identity, dict) or not _CORP_CODE.fullmatch(str(identity.get("corp_code") or "")):
        return False
    key = normalized_corp_name(name)
    names = [identity.get("corp_name")]
    aliases = identity.get("verified_names")
    if isinstance(aliases, list):
        names.extend(aliases)
    return bool(key and any(key == normalized_corp_name(n) for n in names))


def verified_company_identity(selected, profile=None):
    """Store scoped identity, not a global alias; profile must be API-validated."""
    out = {"corp_name": selected["corp_name"], "corp_code": selected["corp_code"]}
    if isinstance(profile, dict) and profile.get("source_corp_code") == selected["corp_code"] and profile.get("basic_source"):
        out["official_company_name"] = profile.get("official_company_name") or selected["corp_name"]
        out["stock_code"] = profile.get("verified_stock_code") or ""
        out["verified_names"] = list(profile.get("verified_names") or [])
    return out


def _positive_count(raw):
    text = str(raw if raw is not None else "").replace(",", "").strip()
    if not re.fullmatch(r"\d+", text):
        return None
    num = int(text)
    return num if 0 < num <= 10000000 else None


def _is_total(value):
    return re.sub(r"\s+", "", str(value or "")) in _EMPLOYEE_TOTAL


def _consistent_total(values):
    numbers = list(values)
    return numbers[0] if numbers and len(set(numbers)) == 1 else None


def parse_annual_employee(data, corp_code, fiscal_year):
    """Accept only staff figures from the requested annual year and company.

    Prefer a single explicit grand total. If absent, sum non-overlapping
    gender/business-sector rows, but never double-count a subtotal.
    Contradictory rows or missing gender/sector labels => unknown.
    """
    if not isinstance(data, dict) or data.get("status") != "000":
        return {}
    fiscal_year = int(fiscal_year)
    employees = []
    for row in data.get("list") or []:
        if not isinstance(row, dict) or str(row.get("corp_code") or "") != corp_code:
            continue
        date_str = _date_string(row.get("stlm_dt"))
        if not date_str or int(date_str[:4]) != fiscal_year:
            continue
        count = _positive_count(row.get("sm"))
        if count is None:
            continue
        sector = re.sub(r"\s+", "", str(row.get("fo_bbm") or ""))
        sex = re.sub(r"\s+", "", str(row.get("sexdstn") or ""))
        if not sector and not sex:
            continue
        employees.append({
            "sector": sector, "sex": sex, "count": count,
            "date": date_str, "rcept_no": str(row.get("rcept_no") or ""),
        })
    if not employees:
        return {}
    # Keep the most recent staff reporting date within this annual year.
    latest = max(row["date"] for row in employees)
    employees = [row for row in employees if row["date"] == latest]
    # Some reports leave the gender field blank on an overall total row.
    # The sector must explicitly say total; blank gender alone is not enough.
    grand_totals = [
        row["count"] for row in employees
        if _is_total(row["sector"])
        and (_is_total(row["sex"]) or row["sex"] in ("", "-", "—"))
    ]
    if grand_totals:
        count = _consistent_total(grand_totals)
    else:
        # Prevent duplicated lines from creating an inflated headcount.
        seen = {}
        for row in employees:
            key = (row["sector"], row["sex"])
            if key in seen and seen[key] != row["count"]:
                return {}
            seen[key] = row["count"]
        if any(not sector or not sex for sector, sex in seen):
            return {}
        total_sectors = {
            sex: count for (sector, sex), count in seen.items()
            if _is_total(sector) and not _is_total(sex)
        }
        if total_sectors and all(sex in ("남", "여") for sex in total_sectors):
            count = sum(total_sectors.values())
        else:
            seen = {
                key: val for key, val in seen.items()
                if not _is_total(key[0])
            }
            if not seen:
                return {}
            sectors = {sector for sector, _ in seen}
            subtotals = {
                sector: seen[(sector, sex)]
                for sector in sectors for sex in ("합계", "총계", "전체", "계")
                if (sector, sex) in seen
            }
            if len(subtotals) == len(sectors):
                count = sum(subtotals.values())
            elif not subtotals and all(
                sex in ("남", "여") for sector, sex in seen
            ):
                count = sum(seen.values())
            else:
                return {}
    if not isinstance(count, int) or not (0 < count <= 10000000):
        return {}
    receipts = {
        row["rcept_no"] for row in employees
        if re.fullmatch(r"\d{14}", row["rcept_no"])
    }
    output = {
        "employee_count": str(count),
        "employee_count_reference_date": latest,
        "employee_count_source": f"Open DART {fiscal_year}년 사업보고서 직원 현황",
    }
    if len(receipts) == 1:
        number = next(iter(receipts))
        output["employee_count_source_url"] = (
            "https://dart.fss.or.kr/dsaf001/main.do?rcpNo=" + number
        )
    return output


def fetch_company_basics(key, corp_code, corp_name, fiscal_year):
    """Best-effort two API calls; missing items never block DART guest startup."""
    if not _CORP_CODE.fullmatch(str(corp_code)):
        raise DartError("DART 기업 고유번호가 올바르지 않습니다.")
    if not (2015 <= int(fiscal_year) <= date.today().year):
        raise DartError("직원 현황 회계연도가 올바르지 않습니다.")
    result = {
        "company_name": corp_name,
        "industry": "", "industry_code": None, "industry_name": None,
        "establishment_date": "", "employee_count": "",
        "basic_source": "", "employee_count_reference_date": "",
        "employee_count_source": "",
    }
    failures = []
    try:
        overview = _json("company.json", key, corp_code=corp_code)
        result.update(parse_company_overview(overview, corp_code, corp_name))
    except DartError:
        failures.append("기업개황")
    try:
        employee_data = _json(
            "empSttus.json", key,
            corp_code=corp_code, bsns_year=str(fiscal_year), reprt_code="11011",
        )
        result.update(parse_annual_employee(employee_data, corp_code, fiscal_year))
    except DartError:
        failures.append("직원 현황")
    result["basic_unavailable"] = failures
    result["employee_target_year"] = fiscal_year
    return result


def merge_missing_company_fields(current, incoming):
    """Fill blanks only. Never silently overwrite manually reviewed values."""
    merged = dict(current or {})
    for field in (
        "industry", "industry_code", "industry_name",
        "establishment_date", "employee_count",
    ):
        if not str(merged.get(field) or "").strip() and incoming.get(field):
            merged[field] = incoming[field]
    if incoming.get("basic_source") and (
        merged.get("industry") == incoming.get("industry")
        or merged.get("establishment_date") == incoming.get("establishment_date")
    ):
        merged["basic_source"] = incoming["basic_source"]
    if incoming.get("employee_count") and (
        merged.get("employee_count") == incoming.get("employee_count")
    ):
        for field in ("employee_count_reference_date", "employee_count_source",
                      "employee_count_source_url"):
            if incoming.get(field):
                merged[field] = incoming[field]
    if incoming.get("employee_target_year"):
        merged["employee_target_year"] = incoming["employee_target_year"]
    if incoming.get("basic_unavailable"):
        merged["basic_unavailable"] = incoming["basic_unavailable"]
    return display_industry_fields(merged)
