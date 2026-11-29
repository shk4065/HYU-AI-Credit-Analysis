"""Read *provisional* company profile changes from a single PDF.

No DB calls, no model calls and no original PDF persistence. For staff
counts require a dated DART "직원 등 현황" table and validate its sum row.
The PDF filename/cover must identify the selected company to prevent
cross-company autofills. No value is treated as independently verified.
"""
import re

from analysis_modules.staff_table_extractor import dated_staff_rows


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
_ESTABLISHED_LABEL = re.compile(
    r"(?:설립(?:연월일|일자|일))\s*[:：]\s*"
    r"((?:19|20)\d{2}[.\/년-]\s*\d{1,2}[.\/월-]\s*\d{1,2}\s*일?)"
)
_ESTABLISHED_NARRATIVE = re.compile(
    r"(?:당사는|회사는|주식회사\s*[가-힣A-Za-z0-9()㈜]+\s*(?:은|는))\s*"
    r"((?:19|20)\d{2}년\s*\d{1,2}월\s*\d{1,2}일)\s*(?:에\s*)?설립"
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


# Shared parser supports the real multiline PyMuPDF text layout.
_dated_staff_rows = dated_staff_rows


def _extract_own_establishment_date(text):
    """Extract the company's own founding date, ignoring parent/affiliate dates."""
    head = (text or "")[:15000]
    # 1순위: '당사는 2011년 2월 9일 설립...' 형태의 본문 서술 우선 매칭
    narrative = _ESTABLISHED_NARRATIVE.search(head)
    if narrative:
        return narrative.group(1).strip()
    # 2순위: 최대주주/계열사 섹션 이전 영역에서만 '설립일자 :' 라벨 매칭
    cutoff = len(head)
    for marker in ("최대주주", "계열회사", "타법인출자", "종속기업"):
        idx = head.find(marker)
        if 0 < idx < cutoff:
            cutoff = idx
    founded = _ESTABLISHED_LABEL.search(head[:cutoff])
    if founded:
        return founded.group(1).strip()
    return None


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
    founded_date = _extract_own_establishment_date(pdf_text)
    if founded_date:
        fields["establishment_date"] = founded_date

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
