"""C팀(2026-11-23) 심사 관점의 평가·검증 항목과 보고서 연결.

C의 실사 검증표 및 5항목 평가 기준을 반영하되 입력 문서에 없는
기업별 사실, 계약, 경쟁력 또는 증빙은 생성하지 않는다.
"""
import re
from difflib import SequenceMatcher


ASSESSMENT_CRITERIA = {
    "products_services": {
        "label": "제품·서비스",
        "focus": "고객 문제 해결력, 제품 완성도, 차별성",
        "strength": "입증된 성능·효율 우위, 상용화 및 실제 매출",
        "caution": "상용화 시점 불명확, 경쟁 제품 대비 차별성 부족",
    },
    "business_model": {
        "label": "사업모델",
        "focus": "수익 창출 구조, 판매 채널, 단가 및 마진",
        "strength": "구체적인 고객·과금 방식과 반복 매출 근거",
        "caution": "일회성 수주 편중, 매출 경로·수익성 근거 부족",
    },
    "technology": {
        "label": "기술 경쟁력",
        "focus": "핵심 기술·특허·인증·진입장벽",
        "strength": "등록 특허·인증·R&D 인력과 내재화된 핵심 기술 근거",
        "caution": "출원만 존재, 핵심 제품과 무관한 기술 또는 외부 기술 의존",
    },
    "market": {
        "label": "시장 경쟁력",
        "focus": "시장 규모·위치, 경쟁사 대비 우위",
        "strength": "근거 있는 시장점유율·레퍼런스·경쟁 우위",
        "caution": "출처 없는 시장 규모·성장 전망 및 경쟁 대응 근거 부족",
    },
    "growth_prospects": {
        "label": "성장 가능성",
        "focus": "매출 확대 로드맵, 신규 거래처, 인력·설비 및 자금",
        "strength": "계약·수주잔고·해외 진출과 현실적인 CAPA·인력 계획",
        "caution": "계약·고객·단가 근거 없는 낙관적 계획 및 운전자금 부족",
    },
}


def rubric_prompt():
    lines = ["C팀 5개 평가 기준에 따라 항목별 강점과 보완 요인을 반드시 구분하세요."]
    for key, spec in ASSESSMENT_CRITERIA.items():
        lines.append(
            f"- {spec['label']} ({key}): 평가 포인트 {spec['focus']}; "
            f"강점 판단 근거 {spec['strength']}; 보완·검증 요인 {spec['caution']}"
        )
    lines += [
        "주의: 위 보완·검증 요인(caution)은 모든 기업에 적용될 수 있는 심사 예시입니다. 이를 해당 기업의 실제 약점이나 미확인 사실처럼 그대로 복사하지 마세요.",
        "assessment_details의 caution에는 입력자료에서 확인된 기업별 보완사항만 쓰고 그 근거를 evidence에 제시하세요. 관련 근거가 없으면 '기업별 보완요인 자료에서 확인되지 않음 — 추가 검증 필요'라고 기재하세요.",
        "자료에서 직접 확인된 사실만 강점으로 쓰세요. 출처·금액·날짜가 없으면 지어내지 말고 '자료에서 확인되지 않음'으로 적으세요.",
        "각 평가항목의 assessment_details에는 strength, caution, evidence를 문자열로 제공하세요.",
        "사업 위험은 이미 발생했거나 자료에서 확인되는 부정적 사업·재무상태(손실, 매출 편중, 유동성 부담 등)로 구분하세요.",
        "자료 검증사항은 장래 매출 전망·마일스톤 일정·계약 조건 등 사실관계나 증빙 확인이 필요한 내용입니다. 아직 발생하지 않은 위험을 실제 발생한 것으로 쓰지 마세요.",
        "자료 검증사항은 document_verifications에, 구조적 사업 위험은 risk_factors에 넣고 양쪽에 같은 항목을 반복하지 마세요.",
        "실사 질문은 자료에 실제 존재하는 제품·거래처·금액·계획을 근거로 작성하고, 검증하려는 수치·기간·계약서·발주서·증빙을 구체적으로 묻되 자료에 없는 고유명사는 절대 넣지 마세요.",
        "유사 목적의 실사 질문을 중복 작성하지 마세요. 전문용어와 띄어쓰기를 검수하세요.",
        "공시 원문 교차검증: 사업의 개요·경영진단(MD&A)의 서술형 텍스트와 재무제표·주석(매출 실적표, 재무상태표 등)의 숫자가 서로 다를 경우, 반드시 감사받은 재무제표 및 주석의 수치를 기준으로 분석하세요.",
        "공시 원문 내 동일 항목의 수치 불일치(예: 본문 매출 비중과 실적표 비중 상이, 유동자산과 현금성자산 혼동, 표 내부 합계 오류 등)가 발견되면 임의로 합산하거나 추측하지 말고, 반드시 document_verifications(자료 검증사항)에 '공시 원문 내 수치 불일치 확인 필요' 항목으로 추가하세요.",
        "매출이 급증했음에도 영업활동현금흐름이 적자이거나 매출채권 대손충당금 설정률이 급등한 경우, 이를 성장성 강점으로만 쓰지 말고 risk_factors(사업 위험)에 '외형 성장 대비 운전자본 부담 및 채권 회수 지연 리스크'로 반드시 반영하세요.",
    ]
    return "\n".join(lines)


def _norm(value):
    return re.sub(r"[^가-힣a-z0-9]", "", str(value or "").lower())


def is_rubric_caution_echo(category, caution):
    """Flag a verbatim rubric example, not a company-specific finding."""
    spec = ASSESSMENT_CRITERIA.get(str(category or ""), {})
    return bool(
        spec and _norm(caution)
        and _norm(caution) == _norm(spec.get("caution"))
    )


def _dict_list(value):
    return value if isinstance(value, list) else []


def split_risk_and_verification(result):
    """Clearly keep known business risks apart from document verification tasks.

    Older results without a risk_type are classified conservatively; requests
    to verify future plans are never presented as confirmed business risks.
    """
    risks = []
    verifications = []
    for risk in _dict_list(result.get("risk_factors")):
        if not isinstance(risk, dict):
            if isinstance(risk, str) and risk.strip():
                verifications.append({"item": risk.strip(), "reason": "분류 근거 확인 필요", "evidence": ""})
            continue
        tag = str(risk.get("risk_type") or risk.get("category") or "").lower()
        item = str(risk.get("item") or "")
        reason = str(risk.get("reason") or "")
        if tag in ("document_verification", "자료 검증사항", "verification"):
            verifications.append(risk)
        elif tag in ("business_risk", "사업 위험"):
            risks.append(risk)
        elif (
            (risk.get("verification_needed") is True or any(
                x in item + " " + reason for x in (
                    "증빙", "확인 필요", "확인할 필요", "검증 필요",
                    "추가 확인", "근거 부족", "목표 검증", "계약 여부",
                    "실현 여부", "예정", "계획 이행",
                )
            ))
            and not any(x in item + " " + reason for x in (
                "영업손실 발생", "매출 감소", "지속 적자", "현금 유출",
                "매출 편중", "부채비율 상승", "유동성 부담",
            ))
        ):
            verifications.append(risk)
        else:
            risks.append(risk)
    for item in _dict_list(result.get("document_verifications")):
        if isinstance(item, dict):
            verifications.append(item)
        elif isinstance(item, str) and item.strip():
            verifications.append({"item": item.strip(), "reason": "자료 증빙 확인 필요"})

    def unique(items):
        output = []
        seen = set()
        for item in items:
            signature = (_norm(item.get("item")), _norm(item.get("reason")))
            if signature in seen:
                continue
            seen.add(signature)
            output.append(item)
        return output

    result["risk_factors"] = unique(risks)
    result["document_verifications"] = unique(verifications)
    return result


_VAGUE_QUESTIONS = (
    ("향후 매출 성장 가능성", "자료에 제시된 매출 목표 중 계약서·발주서·수주잔고로 확정된 금액과 비율 및 남은 목표의 실현 근거는 무엇입니까?"),
    ("영업이익이 개선될 수", "자료에 수익성 개선 계획이 있다면 손익분기점 목표 시점, 필요한 매출 규모와 원가·판관비 절감 근거를 제시할 수 있습니까?"),
    ("주요 거래처와의 관계는 안정", "주요 거래처별 매출 비중, 계약 기간, 재계약 조건 및 거래처 다변화 계획을 계약서 등으로 확인할 수 있습니까?"),
    ("자금 운용 계획은 안정", "예정된 투자·차입 및 운전자금 소요 일정과 현금 유입·상환 계획을 근거 자료로 확인할 수 있습니까?"),
)


def make_question_specific(question):
    """Replace only known generic patterns with evidence-focused questions."""
    text = str(question or "").strip()
    for pattern, concrete in _VAGUE_QUESTIONS:
        if pattern in text:
            return concrete
    return text


def is_duplicate_question(question, existing, category=""):
    normalized = _norm(question)
    if not normalized:
        return True
    for older in existing:
        previous = str(older.get("question") or "")
        old_norm = _norm(previous)
        if normalized == old_norm:
            return True
        old_category = str(older.get("category") or "")
        if category and old_category and category != old_category:
            continue
        if min(len(normalized), len(old_norm)) >= 25 and SequenceMatcher(
            None, normalized, old_norm
        ).ratio() >= 0.92:
            return True
    return False


def _question_text(item):
    if isinstance(item, dict):
        return str(item.get("question") or "").strip()
    if not isinstance(item, str):
        return ""
    return re.sub(r"^\[(?:AI 생성 질문|규칙 기반 확인 질문|엑셀 원본 질문)\]\s*", "", item).strip()


def build_inspection_report_section(company_result, inspection_result):
    """Render pending presurvey questions even if no answers were recorded."""
    company_result = company_result if isinstance(company_result, dict) else {}
    inspection_result = inspection_result if isinstance(inspection_result, dict) else {}

    source_questions = company_result.get("question_details") or company_result.get("field_inspection_questions") or []
    prepared = []
    for item in source_questions:
        question = _question_text(item)
        category = str(item.get("category") or "") if isinstance(item, dict) else ""
        if question and not is_duplicate_question(question, prepared, category):
            prepared.append({"question": question, "category": category})

    answers = [x for x in inspection_result.get("answers", []) if isinstance(x, dict)]
    by_question = {_norm(row.get("question")): row for row in answers if row.get("question")}
    # Retain historical answered questions even if C recomputed its new questions.
    for item in answers:
        question = str(item.get("question") or "").strip()
        if question and not is_duplicate_question(question, prepared):
            prepared.append({"question": question, "category": str(item.get("category") or "")})

    lines = ["4. 현장실사 준비 및 결과", "", "사전 확인 질문 및 답변"]
    if prepared:
        completed = 0
        for index, item in enumerate(prepared, 1):
            question = item["question"]
            answer = by_question.get(_norm(question), {})
            status = str(answer.get("status") or "미확인")
            if status == "확인 완료":
                completed += 1
            lines += [
                f"{index}. 질문: {question}",
                f"  확인 상태: {status} (담당자 입력)",
                f"  실사 답변: {answer.get('answer') or '미입력'}",
                f"  확인 증빙자료: {answer.get('evidence') or '미입력'}",
            ]
        lines.insert(3, f"담당자 입력 기준 확인 완료: {completed}건 / 총 {len(prepared)}건")
    else:
        lines.append("기업분석 질문이 생성되지 않았습니다. 질문 생성 후 검토해 주세요.")
    if not answers:
        lines.append("현장실사 답변 미입력 — 위 사전 질문은 확인 완료된 사실이 아닙니다.")

    lines.extend(["", "AI 분석에서 제안한 추가 요청자료"])
    documents = company_result.get("additional_documents", [])
    if isinstance(documents, str):
        documents = [documents]
    clean_docs = [x.strip() for x in documents if isinstance(x, str) and x.strip()] if isinstance(documents, list) else []
    for item in dict.fromkeys(clean_docs):
        lines.append(f"- {item}")
    if not clean_docs:
        lines.append("- 별도 제안 없음")

    lines.extend(["", "현장실사 추가 메모", str(inspection_result.get("additional_notes") or "미입력")])
    lines.append("")
    lines.append("담당자 추가 요청자료")
    extra = inspection_result.get("missing_documents")
    if isinstance(extra, list):
        extra = "\n".join(str(x) for x in extra)
    lines.append(str(extra or "미입력"))
    lines.append("※ 확인 상태는 담당자 입력 기록이며 증빙자료를 독립 검증했다는 의미가 아닙니다.")
    return "\n".join(lines)
