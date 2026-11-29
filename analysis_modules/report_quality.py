"""Pure presentation/quality notes for AI company review report drafts.

Keep stored AI outputs immutable; add transparent provenance and warnings
rather than silently "fixing" a user's report or independently verifying facts.
"""
import re


def financial_basis_note(financial_result):
    if not isinstance(financial_result, dict) or not financial_result:
        return "분석 결과 없음 — 원본 재무제표 및 회계연도 확인 필요"
    years = financial_result.get("financial_years")
    if isinstance(years, list) and len(years) >= 2 and all(
        isinstance(v, int) and not isinstance(v, bool) for v in years
    ):
        year_label = f"{min(years)}~{max(years)}년"
    else:
        year_label = "기준 회계연도 미기록"
    unit = str(financial_result.get("unit") or "미기록")
    source = financial_result.get("source")
    verification = (
        "담당자가 입력·확인한 수치 기반(원본 대조 책임은 담당자에게 있음)"
        if source == "user_reviewed_financial_values"
        else "입력 수치의 원본 대조 상태 미기록"
    )
    return (
        f"{year_label} · 단위 {unit} · {verification} · "
        "연결/별도 재무제표 기준은 원본에서 재확인"
    )


def employee_reference_note(company_info):
    if not isinstance(company_info, dict):
        return "직원 수 기준일 미기록 — 원본 공시와 대조 필요"
    value = company_info.get("employee_count_reference_date")
    if isinstance(value, str) and re.fullmatch(r"20\d{2}-\d{2}-\d{2}", value):
        return value + " (담당자가 문서 원문과 대조 필요)"
    return "직원 수 기준일 미기록 — 원본 공시와 대조 필요"


def stale_opinion_note(has_opinion, cached_opinion):
    if has_opinion and not cached_opinion:
        return (
            "※ 주의: 기존 AI 종합 검토의견 생성 당시 자료와 현재 "
            "기업정보·재무분석·현장실사 입력이 다릅니다. "
            "재검토하고 필요하면 담당자가 재생성·수정해야 합니다."
        )
    return ""


def quality_warnings(report_text, inspection_result=None, current_year=2026):
    """Review notices only; never alter stored opinion/inspection text."""
    warnings = []
    text = report_text or ""
    inspection = inspection_result if isinstance(inspection_result, dict) else {}
    if "실사실제" in text:
        warnings.append("본문에 '실사실제' 중복 오탈자가 있습니다. 수정 후 제출하세요.")
    notes = str(inspection.get("additional_notes") or "").strip().casefold()
    if notes in ("ㅇㅇ", "test", "테스트", "테스트중", "asdf", "abc"):
        warnings.append("현장실사 메모에 테스트용 문구가 남아 있습니다.")
    if current_year >= 2026 and re.search(r"(?:25년|2025년)\s*상반기\s*양산\s*예정", text):
        warnings.append(
            "2025년 상반기 양산 '예정' 표현이 현재 시점 이전의 계획입니다. "
            "실제 이행 여부는 별도 확인이 필요합니다."
        )
    if "AI 종합 검토의견 생성 당시 자료" in text:
        warnings.append("저장된 AI 검토의견과 최신 입력정보가 달라 재검토가 필요합니다.")
    if re.search(r"유동자산.*현금\s*및\s*현금성자산과\s*단기금융상품을\s*모두\s*포함", text):
        warnings.append(
            "공시 MD&A의 오기(유동자산 총계를 현금성자산+단기금융상품 합계로 잘못 서술한 문구)가 "
            "그대로 인용되었습니다. 재무상태표 주석 기준으로 수정이 필요합니다."
        )
    if "93%" in text and ("72.9" in text or "73%" in text):
        warnings.append(
            "보고서 내에 상이한 매출 비중 수치(개요 93% vs 실적표 72.9%)가 혼재되어 있습니다. "
            "재무제표 및 매출실적표 기준으로 통일했는지 확인하세요."
        )
    if any(k in text for k in ("수치 불일치", "원문 상이", "합계 불일치", "오기")):
        warnings.append(
            "원본 공시서류 자체에 수치 불일치 또는 오기가 감지되었습니다. "
            "재무제표 본문 및 감사보고서 주석 수치를 최우선 기준으로 대조하세요."
        )
    return warnings
