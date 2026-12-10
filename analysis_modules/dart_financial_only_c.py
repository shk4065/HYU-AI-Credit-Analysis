"""Conservative financial-only input and result validation for C's Gemini path.

DART's numeric API contains NO business-report narrative. Do not infer
products, technology, business models, customers, or market competitiveness.
"""
import hashlib
import json

BUSINESS_KEYS = ("products_services", "business_model", "technology", "market", "growth_prospects")
UNVERIFIED = "사업보고서의 사업내용 원문이 없어 확인되지 않음"


def financial_only_source(company_id, company_name, financial_result):
    """Make an evidence-limited input text only for reviewed B results.

    Never use another company's financial result. No raw API key or personal
    records are included.
    """
    if not str(company_id or "").startswith("guest-"):
        return ""
    if not isinstance(financial_result, dict):
        return ""
    if str(financial_result.get("company_scope", "")) != str(company_id):
        return ""
    if financial_result.get("status") != "success":
        return ""
    if financial_result.get("source") != "user_reviewed_financial_values":
        return ""
    indicators = financial_result.get("indicators") or {}
    if not isinstance(indicators, dict) or not any(
        isinstance(v, (int, float)) and not isinstance(v, bool) for v in indicators.values()
    ):
        return ""
    allowed = (
        ("revenue_growth_rate", "매출액 증가율"),
        ("operating_margin", "영업이익률"),
        ("debt_ratio", "부채비율"),
        ("current_ratio", "유동비율"),
    )
    years = financial_result.get("financial_years") or []
    lines = [
        "사업의 내용 — 자료 부족: 실제 사업내용 원문이 제공되지 않음",
        "이 문서는 DART 사업보고서 원문이 아니라 사용자가 확인하고 실행한 B 재무분석 결과의 제한적 요약임.",
        "제품·서비스, 사업모델, 기술력, 시장점유율, 고객사, 특허, 성장전망은 확인되지 않음. 추정하지 말 것.",
        f"분석대상 기업: {str(company_name or '')[:120]}",
        "재무정보 원본: DART API에서 조회한 후보를 담당자가 검증한 입력값(공시 정정 여부는 별도 확인 필요)",
        f"재무 회계연도: {', '.join(str(y) for y in years[:2])}",
        f"금액 단위: {str(financial_result.get('unit') or '미확인')[:20]}",
    ]
    for key, label in allowed:
        value = indicators.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            lines.append(f"{label}: {value}%")
    for item in (financial_result.get("risk_factors") or [])[:12]:
        if isinstance(item, dict):
            label = str(item.get("item") or "")[:90]
            reason = str(item.get("reason") or item.get("result") or "")[:250]
            lines.append(f"재무 위험 신호: {label} — {reason}")
    for item in (financial_result.get("additional_checks") or [])[:12]:
        lines.append("재무 추가 확인 필요: " + str(item)[:250])
    return "\n".join(lines)


def financial_only_fingerprint(source):
    return hashlib.sha256(source.encode("utf-8")).hexdigest()


def constrain_financial_only_result(result, company_name, financial_result):
    """Replace unsupported Gemini business claims with explicit unknowns.

    Keep the caller's normal status/error handling; C's model must actually
    succeed before a guest financial-only analysis is published.
    """
    if result.get("status") != "success" or result.get("analysis_mode") not in ("gemini", "openai", "groq"):
        return result
    result["financial_only"] = True
    result["financial_only_notice"] = (
        "PDF 사업내용 없이 B 재무분석 결과만 사용했습니다. 제품·기술·시장·성장성은 평가하지 "
        "않았으며, 재무 위험 신호 및 확인 질문만 참고할 수 있습니다."
    )
    result["company_info"] = {
        "company_name": str(company_name or ""),
        "business_fields": [], "history": [], "products_services": [],
        "customers_partners": [], "sites_facilities": [],
    }
    result["business_analysis"] = {key: UNVERIFIED for key in BUSINESS_KEYS}
    result["assessment_details"] = {
        key: {"strength": UNVERIFIED, "caution": UNVERIFIED, "evidence": "사업내용 원문 미제공"}
        for key in BUSINESS_KEYS
    }
    result["confirmed_facts"] = []
    result["analysis_opinions"] = []
    result["risk_factors"] = [
        {"item": str(item.get("item") or "재무 확인사항")[:120],
         "reason": str(item.get("reason") or item.get("result") or "")[:350],
         "evidence": "B 재무분석 결과", "risk_type": "financial_risk",
         "verification_needed": True}
        for item in (financial_result.get("risk_factors") or [])
        if isinstance(item, dict)
    ]
    checks = [str(x).strip() for x in (financial_result.get("additional_checks") or []) if str(x).strip()]
    if not checks:
        checks = ["재무제표 금액 및 연결·별도 기준과 공시 정정 여부를 확인하세요."]
    result["document_verifications"] = [
        {"item": "사업 내용 원문 확보", "reason": "사업모델·기술·시장 검증을 위한 사업보고서 또는 사업계획서가 필요합니다.",
         "evidence": "사업내용 PDF 미제공", "risk_type": "document_verification"}
    ]
    result["field_inspection_questions"] = [
        f"[재무 확인 질문] {check}" for check in checks[:10]
    ]
    result["question_details"] = [
        {"type": "재무 확인 질문", "category": "재무", "question": check,
         "purpose": "재무 상태 원인 및 대응 계획 확인", "related_risk": "B 재무분석 결과"}
        for check in checks[:10]
    ]
    result["additional_documents"] = [
        "사업내용 확인용 사업보고서·사업계획서",
        "재무 위험 신호 관련 차입금 현황 및 상환·자금수지 계획(해당 시)",
    ]
    return result
