"""Read *provisional* company profile changes from a single PDF.

No DB calls, no model calls and no original PDF persistence. For staff
counts require a dated DART "직원 등 현황" table and validate its sum row.
The PDF filename/cover must identify the selected company to prevent
cross-company autofills. No value is treated as independently verified.
"""
from datetime import date
import re

from analysis_modules.employee_latest import EMPLOYEE_HEADING, REFERENCE_DATE


_COVER_COMPANY = re.compile(
    r"(?mi)^\s*회\s*사\s*명\s*[:：]?\s*([^\n]{2,90})\s*$"
)
_STAFF_TOTAL = re.compile(r"(?m)^[ \t]*합\s*계[ \t]+([^\n]{3,250})")
_AVG_TENURE = re.compile(r"(?<!\d)\d{1,2}\.\d+(?=\s|$)")
_SECTION_END = re.compile(
    r"(?m)^[ \t]*(?:[가-힣]|[1-9][0-9]?)\.[ \t]+"
    r"(?:미등기|육아|이사|임원|직원|계약|보수|종업원|연구개발)"
)
_REGISTRATION = re.compile(
    r"사업자\s*등록\s*번호\s*[:：]?\s*(\d{3}[- ]?\d{2}[- ]?\d{5})"
)
_ESTABLISHED = re.compile(
    r"(?:설립(?:연월일|일자|일))\s*[:：]\s*"
    r"((?:19|20)\d{2}[.\/년-]\s*\d{1,2}[.\/월-]\s*\d{1,2}(?:일)?)"
)


def normalize_company_name(value):
    text = (value or "").casefold()
    text = re.sub(r"(?i)주식회사|㈜|\(\s*주\s*\)|（\s*주\s*）", "", text)
    return re.sub(r"[^0-9a-z가-힣]", "", text)


def company_identity_matches(pdf_text, pdf_filename, expected_company):
    """Match selected company from filename or first cover, reject conflicts."""
    expected = normalize_company_name(expected_company)
    if not expected:
        return False
    cover = _COVER_COMPANY.search((pdf_text or "")[:12000])
    if cover:
        stated = normalize_company_name(cover.group(1))
        # A named cover page overrides the filename; do not mix companies.
        return stated == expected
    filename = normalize_company_name(pdf_filename)
    return bool(expected in filename)


def _dated_staff_rows(pdf_text):
    rows = []
    for heading in EMPLOYEE_HEADING.finditer(pdf_text or ""):
        section = pdf_text[heading.end():heading.end() + 7000]
        reference = REFERENCE_DATE.search(section[:1300])
        if not reference:
            continue
        try:
            asof = date(*(int(v) for v in reference.groups())).isoformat()
        except ValueError:
            continue

        # Restrict number extraction to this table, not the following
        # remuneration/childcare sections on the same PDF page.
        after_header = section[reference.end():]
        next_heading = _SECTION_END.search(after_header)
        if next_heading and next_heading.start() > 100:
            after_header = after_header[:next_heading.start()]

        counts = set()
        for match in _STAFF_TOTAL.finditer(after_header[:5400]):
            tenure = _AVG_TENURE.search(match.group(1))
            if not tenure:
                continue
            before_average = match.group(1)[:tenure.start()]
            nums = [int(n.replace(",", "")) for n in re.findall(
                r"\d[\d,]*", before_average
            )]
            if len(nums) < 3:
                continue
            regular, total = nums[0], nums[-1]
            if (1 <= regular <= total <= 1_000_000
                    and total - regular in nums[1:-1]):
                counts.add(total)
        if len(counts) == 1:
            rows.append((asof, next(iter(counts))))
        elif len(counts) > 1:
            rows.append((asof, None))
        else:
            # A dated staff heading with unreadable totals must not be
            # silently replaced by an older or unrelated headcount.
            rows.append((asof, None))
    return rows


def extract_pdf_profile_suggestions(pdf_text, pdf_filename, expected_company):
    """Return safe, review-only suggestions for one selected company's PDF.

    Fields are explicitly sourced; missing values are never filled by guesses.
    """
    if not company_identity_matches(pdf_text, pdf_filename, expected_company):
        return {
            "status": "wrong_company",
            "fields": {},
            "staff_reference_date": None,
            "source_file": pdf_filename,
            "note": "선택된 기업과 PDF의 회사명이 일치하는지 확인할 수 없습니다.",
        }

    rows = _dated_staff_rows(pdf_text)
    fields = {}
    asof = max((r[0] for r in rows), default=None)
    if asof:
        newest = [count for day, count in rows if day == asof]
        if newest and all(value is not None for value in newest) and len(set(newest)) == 1:
            fields["employee_count"] = str(newest[0])

    # Only use first-page clearly-labelled values. Narrative/related-party
    # details may describe other companies and must not replace the owner.
    header = (pdf_text or "")[:12000]
    reg = _REGISTRATION.search(header)
    if reg:
        fields["business_registration_number"] = re.sub(r"\D", "", reg.group(1))
    founded = _ESTABLISHED.search(header)
    if founded:
        fields["establishment_date"] = founded.group(1).strip()

    return {
        "status": (
            "staff_ambiguous" if asof and "employee_count" not in fields
            else "found" if fields else "no_supported_fields"
        ),
        "fields": fields,
        "staff_reference_date": asof,
        "source_file": pdf_filename,
        "note": (
            "PDF의 직원 현황 합계가 불명확하여 직원 수를 자동 입력하지 않았습니다."
            if asof and "employee_count" not in fields else ""
        ),
    }


def safe_apply_pdf_suggestions(existing, suggestions):
    """Only offer staff changes and fill truly empty stable details.

    Do not auto-change company identity, existing business registration,
    existing establishment date, industry description or KSIC classification.
    The user may still edit those manually.
    """
    fields = suggestions.get("fields", {})
    result = {}
    if fields.get("employee_count"):
        result["employee_count"] = fields["employee_count"]
    for key in ("business_registration_number", "establishment_date"):
        if fields.get(key) and not str(existing.get(key) or "").strip():
            result[key] = fields[key]
    return result
