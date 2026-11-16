"""기업분석 모듈 (C 담당) - PDF 텍스트 및 XLSX 구조화 자료 지원.

Python 3.12+
필수(엑셀 입력): pandas, openpyxl
선택(생성형 AI): openai

공개 함수:
    run_company_analysis(text: str) -> dict
    load_company_data_from_excel(file_path: str, sheet_name: str) -> dict
    run_company_analysis_from_excel(file_path: str, sheet_name: str,
                                    company_name: str | None = None) -> dict

주의: 이 모듈은 심사 보조용이며 신용등급, 보증 승인/거절을 결정하지 않습니다.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

try:
    import pandas as pd
except ImportError:  # 텍스트 입력 기능은 pandas 없이도 사용 가능
    pd = None

try:
    from openai import OpenAI
except ImportError:  # AI 기능은 선택 사항
    OpenAI = None


REQUIRED_ANALYSIS_KEYS = (
    "products_services", "business_model", "technology", "market", "growth_prospects"
)
ANALYSIS_SHEET = "기업분석_C"
INSPECTION_SHEET = "현장실사_C"

SYSTEM_PROMPT = """당신은 기업 신용분석 및 현장실사 담당자를 보조하는 분석가다.
반드시 제공된 입력자료만 근거로 분석하고, 외부 지식이나 상식으로 빈칸을 채우지 않는다.
자료에 없는 시장 규모, 성장률, 경쟁사, 특허·인증, 고객사, 매출 전망 등은 만들지 말고
'자료에서 확인되지 않음'이라고 쓴다. 직접 확인된 사실과 해석·추론을 명확히 구분한다.
추론에는 근거가 된 입력자료 문구를 연결한다. 확인되지 않은 사실은 추가 확인사항으로 제시한다.
위험요인은 단정하지 말고 근거와 확인 필요성을 쓴다. 현장실사 질문은 구체적이어야 한다.
최종 신용등급, 보증 승인/거절 또는 보증한도를 판단하지 않는다.
반드시 JSON 객체만 반환한다.
"""

JSON_INSTRUCTION = """다음 구조로 JSON을 반환한다.
{
 "company_info": {"company_name": null, "business_fields": [], "history": [],
  "products_services": [], "customers_partners": [], "sites_facilities": []},
 "business_analysis": {"products_services": "", "business_model": "", "technology": "",
  "market": "", "growth_prospects": ""},
 "confirmed_facts": [{"claim": "", "evidence": "", "source": ""}],
 "analysis_opinions": [{"item": "", "opinion": "추론: ...", "basis": ""}],
 "risk_factors": [{"item": "", "reason": "", "evidence": "", "verification_needed": true}],
 "field_inspection_questions": [{"category": "", "question": "", "purpose": "", "related_risk": ""}],
 "additional_documents": []
}
"""

def _empty_result(company_name: str | None = None, error: str | None = None) -> dict:
    result = {
        "status": "error" if error else "success",
        "company_name": company_name,
        "company_info": {
            "company_name": company_name, "business_fields": [], "history": [],
            "products_services": [], "customers_partners": [], "sites_facilities": []
        },
        "business_analysis": {k: "자료에서 확인되지 않음" for k in REQUIRED_ANALYSIS_KEYS},
        "confirmed_facts": [], "analysis_opinions": [],
        "risk_factors": [], "field_inspection_questions": [],
        "additional_documents": [], "question_details": [],
        "analysis_mode": "fallback", "errors": [error] if error else []
    }
    return result

def _clean(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd is not None and pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).strip()

def _safe_json_object(raw: str) -> dict:
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.I)
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError:
        start, end = raw.find("{"), raw.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("AI 응답에서 JSON 객체를 찾을 수 없습니다.")
        obj = json.loads(raw[start:end + 1])
    if not isinstance(obj, dict):
        raise ValueError("AI 응답 최상위 값이 JSON 객체가 아닙니다.")
    return obj

def _text_to_records(text: str) -> dict:
    """텍스트 입력의 원문을 보존하며, 섹션 제목/문장 단위로 제한적으로 구조화."""
    lines = [x.strip(" \t-•") for x in text.splitlines() if x.strip()]
    company = None
    for line in lines[:12]:
        m = re.search(r"(?:회사명|기업명|법인명)\s*[:：]\s*(.+)", line)
        if m:
            company = m.group(1).strip()
            break
    if company is None:
        m = re.search(r"([가-힣A-Za-z0-9㈜().·\- ]{2,30}(?:주식회사|㈜))", text)
        company = m.group(1).strip() if m else None
    return {
        "company_name": company,
        "raw_text": text,
        "rows": [{"항목": "원문", "확인 내용": line, "추가 확인사항": ""}
                 for line in lines],
        "source_sheet": "text_input"
    }

def _format_items(items: list[str]) -> str:
    return "\n".join(f"- {x}" for x in items) if items else "자료에서 확인되지 않음"

def _fallback_analysis(company_data: dict) -> dict:
    """원문 문구를 사실로 유지하는 규칙 기반 분석. 외부 사실을 추가하지 않는다."""
    name = company_data.get("company_name")
    rows = company_data.get("rows", [])
    facts, directions = [], []
    for row in rows:
        item = _clean(row.get("분석 항목") or row.get("항목"))
        fact = _clean(row.get("공개자료에서 확인되는 내용") or row.get("확인 내용"))
        direction = _clean(row.get("분석 방향 / 추가 확인사항") or row.get("추가 확인사항"))
        if fact:
            facts.append({"claim": f"{item}: {fact}" if item else fact,
                          "evidence": fact, "source": company_data.get("source_sheet", "입력 텍스트")})
        if direction:
            directions.append({"item": item or "추가 확인사항", "opinion": "추론/확인 필요: " + direction,
                               "basis": fact or "해당 항목의 원문 자료 공백"})
    def select(terms):
        return [f["claim"] for f in facts if any(t.lower() in f["claim"].lower() for t in terms)]
    # 분석 항목을 먼저 확인해 인접 항목의 단어가 잘못 섞이지 않도록 제한한다.
    product_facts = [f["claim"] for f in facts
                     if any(t in f["claim"] for t in ["주요 제품", "주요 사업", "제품", "솔루션", "서비스"])]
    business_facts = [f["claim"] for f in facts
                      if any(t in f["claim"] for t in ["사업 구조", "주요 사업", "매출 구성", "사업모델", "기업 분류"])]
    tech_facts = [f["claim"] for f in facts
                  if any(t in f["claim"] for t in ["기술", "연구개발", "자동화", "MES", "SCM", "AMR"])]
    market_terms = ["목표 시장", "시장 규모", "시장 성장", "시장 성장률", "경쟁사", "시장점유율", "시장 진입장벽"]
    market_facts = [f["claim"] for f in facts if any(t in f["claim"] for t in market_terms)]
    growth_terms = ["신규 사업", "확장 사업", "성장 계획", "매출 성장", "수주 계획", "투자 계획"]
    growth_facts = [f["claim"] for f in facts if any(t in f["claim"] for t in growth_terms)]
    # 모호한 단어(예: '연결해 확인')는 위험으로 분류하지 않고 명시적 표현만 사용한다.
    risk_terms = {
        "영업손실/적자": ["영업손실", "적자"],
        "프로젝트형 매출 및 수행 위험": ["프로젝트형 매출", "프로젝트 원가", "원가 초과", "프로젝트 수행 부담"],
        "고객 집중 위험": ["고객 집중", "상위 5개 고객", "고객별 매출 비중"],
        "자회사 관련 위험": ["자회사", "종속회사"],
        "설비투자 및 현금흐름 위험": ["설비투자", "CAPEX"],
        "시장·공급망·규제 위험": ["공급망", "규제", "경기 변동", "지정학"]
    }
    risks = []
    for row in rows:
        item = _clean(row.get("분석 항목") or row.get("항목"))
        fact = _clean(row.get("공개자료에서 확인되는 내용") or row.get("확인 내용"))
        direction = _clean(row.get("분석 방향 / 추가 확인사항") or row.get("추가 확인사항"))
        combined = f"{item} {fact} {direction}"
        for label, terms in risk_terms.items():
            matched = [t for t in terms if t.lower() in combined.lower()]
            if matched:
                evidence = fact or direction
                risks.append({
                    "item": label,
                    "reason": direction or f"원문에 '{', '.join(matched)}' 관련 내용이 있어 영향 확인이 필요합니다.",
                    "evidence": evidence,
                    "source": company_data.get("source_sheet", "입력자료"),
                    "verification_needed": True
                })
    # 중복 위험 제거
    unique_risks, seen = [], set()
    for r in risks:
        key = (r["item"], r["evidence"])
        if key not in seen:
            unique_risks.append(r); seen.add(key)
    if not unique_risks and directions:
        for d in directions:
            unique_risks.append({"item": d["item"], "reason": d["opinion"],
                                 "evidence": d["basis"], "source": company_data.get("source_sheet", "입력자료"),
                                 "verification_needed": True})
    analyses = {
        "products_services": "[자료에서 확인되는 사실]\n" + _format_items(product_facts) +
          "\n\n[분석/추론]\n제품별 기능, 고객 제공가치, 실제 판매·납품 및 검수 실적은 자료에서 충분히 확인되지 않습니다. 제품별 매출과 계약·납품·검수 증빙을 확인해야 합니다.",
        "business_model": "[자료에서 확인되는 사실]\n" + _format_items(business_facts) +
          "\n\n[분석/추론]\n수익원별 매출 인식 기준, 반복 매출 여부, 주요 고객별 매출 비중 및 거래 지속성은 자료만으로 확인되지 않습니다.",
        "technology": "[자료에서 확인되는 사실]\n" + _format_items(tech_facts) +
          "\n\n[분석/추론]\n기술의 실제 적용·상용화 수준, 특허·인증 보유 여부, 경쟁기술 대비 성능은 별도 증빙으로 확인해야 합니다.",
        "market": "[자료에서 확인되는 사실]\n" + _format_items(market_facts) +
          "\n\n[분석/추론]\n시장 규모·성장률·구체적 경쟁사·시장점유율은 제공 자료에서 확인되지 않습니다.",
        "growth_prospects": "[자료에서 확인되는 사실]\n" + _format_items(growth_facts) +
          "\n\n[분석/추론]\n성장 가능성은 제시된 사업 확장·매출 관련 내용을 바탕으로 추가 검토할 수 있으나, 구체적인 매출 전망은 수주잔고, 계약, 투자계획 및 현금흐름 자료로 검증해야 합니다."
    }
    company_info = {
        "company_name": name,
        "business_fields": business_facts,
        "history": [],
        "products_services": product_facts,
        "customers_partners": select(["고객", "거래처", "파트너"]),
        "sites_facilities": select(["사업장", "생산시설", "공장", "시설"])
    }
    return {
        "status": "success", "company_name": name, "company_info": company_info,
        "business_analysis": analyses, "confirmed_facts": facts,
        "analysis_opinions": directions, "risk_factors": unique_risks,
        "additional_documents": [],
        "field_inspection_questions": [], "question_details": [],
        "analysis_mode": "fallback", "errors": []
    }

def _additional_questions(company_data: dict, risks: list[dict]) -> list[dict]:
    """시트에 적힌 추가 확인 방향/위험을 현장 질문으로 변환. 숫자·사실은 창작하지 않음."""
    name = company_data.get("company_name") or ""
    joined = " ".join(_clean(v) for row in company_data.get("rows", []) for v in row.values())
    qs = []
    def add(category, question, purpose, risk):
        qs.append({"type": "추가 생성 질문", "category": category, "question": question,
                   "purpose": purpose, "related_risk": risk})
    if "LS티라유텍" in name or any(k in joined for k in ["스마트팩토리", "수주잔고", "프로젝트"]):
        add("매출·수주", "최근 수주잔고를 프로젝트별 계약금액, 잔여 수행액, 예상 매출 인식 시점으로 구분한 자료를 제시해 주시겠습니까?",
            "수주가 실제 매출로 전환되는 시점과 매출 가시성 확인", "수주잔고 및 매출 인식 불확실성")
        add("수익성", "최근 완료·진행 프로젝트별 예정원가와 실제원가의 차이, 원가 초과 또는 일정 지연의 원인을 설명해 주시겠습니까?",
            "프로젝트별 수익성과 영업손실 원인 확인", "프로젝트 원가 및 수행 위험")
        add("고객 집중", "최근 3개 사업연도 상위 고객별 매출액·비중·거래기간과 향후 발주 또는 계약 갱신 계획을 확인할 수 있습니까?",
            "고객 집중도와 거래 지속성 확인", "주요 고객 의존도")
        add("기술·제품", "MES·SCM·AMR 등 주요 솔루션별 실제 납품처, 검수 완료 여부, 현재 운영 현황과 고객 성과를 입증할 자료를 제시해 주시겠습니까?",
            "기술의 실제 상용화 및 사업화 실적 확인", "기술 상용화 및 사업화 실적")
        add("자회사", "연결 대상 자회사별 최근 사업연도 매출·영업손익과 모회사 대여금·지급보증·내부거래 내역을 제공해 주시겠습니까?",
            "연결 범위 내 손익 및 재무지원 부담 확인", "자회사 손익 및 재무지원 부담")
        add("운전자금", "프로젝트별 선투입 원가, 계약금·중도금·잔금 조건, 매출채권 회수기간을 확인할 수 있는 자료를 제시해 주시겠습니까?",
            "프로젝트 수행에 따른 운전자금 소요와 회수 시차 확인", "운전자금 및 현금흐름 위험")
    if "삼성전자" in name or any(k in joined for k in ["DX", "DS", "반도체", "설비투자"]):
        add("기술 경쟁력", "핵심 기술별 연구개발 성과와 특허·인증 현황, 주요 제품 적용 사례 및 경쟁 제품 대비 차별성을 입증할 자료를 제시해 주시겠습니까?",
            "기술 경쟁력의 객관적 증빙 확인", "기술 경쟁력의 객관적 입증")
        add("설비투자", "향후 설비투자 계획의 연도별 금액과 조달재원, 투자 이후 예상 현금흐름 및 가동률 산정 근거를 제시해 주시겠습니까?",
            "투자 부담과 현금흐름 영향 확인", "설비투자 및 현금흐름 위험")
    return qs

def _run_ai(company_data: dict) -> dict:
    if OpenAI is None:
        raise RuntimeError("openai 패키지가 설치되지 않았습니다.")
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY 환경변수가 설정되지 않았습니다.")
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    client = OpenAI(api_key=api_key)
    payload = {
        "company_name": company_data.get("company_name"),
        "source_sheet": company_data.get("source_sheet"),
        "rows": company_data.get("rows", []),
        "raw_text": company_data.get("raw_text", "")
    }
    response = client.chat.completions.create(
        model=model,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT + "\n" + JSON_INSTRUCTION},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}
        ],
    )
    content = response.choices[0].message.content or ""
    data = _safe_json_object(content)
    return data

def _merge_ai(base: dict, ai: dict) -> dict:
    """모델 응답의 알려진 키만 병합하고 기존 호환 키는 보존."""
    if isinstance(ai.get("business_analysis"), dict):
        for key in REQUIRED_ANALYSIS_KEYS:
            value = ai["business_analysis"].get(key)
            if isinstance(value, str) and value.strip():
                base["business_analysis"][key] = value
    for key in ("company_info", "confirmed_facts", "analysis_opinions", "risk_factors",
                "field_inspection_questions", "additional_documents"):
        if key in ai and isinstance(ai[key], (dict, list)):
            base[key] = ai[key]
    base["analysis_mode"] = "openai"
    return base

def _finalize_questions(result: dict, company_data: dict, existing_questions: list[dict] | None = None) -> None:
    details = []
    for q in existing_questions or []:
        question = _clean(q.get("질문"))
        if question:
            details.append({
                "type": "엑셀 원본 질문", "category": _clean(q.get("분야")),
                "question": question, "purpose": "원본 현장실사 시트에 기재된 질문",
                "related_risk": _clean(q.get("요청 자료 / 확인 근거"))
            })
    # AI 질문이 있으면 추가로 포함하되 원본 질문과 접두어로 구분
    for q in result.get("field_inspection_questions", []):
        if isinstance(q, dict) and q.get("question"):
            details.append({"type": "AI 생성 질문", **q})
        elif isinstance(q, str):
            details.append({"type": "AI 생성 질문", "question": q, "category": "", "purpose": "", "related_risk": ""})
    details.extend(_additional_questions(company_data, result.get("risk_factors", [])))
    # 중복 질문 제거
    unique, seen = [], set()
    for item in details:
        key = _clean(item.get("question"))
        if key and key not in seen:
            unique.append(item); seen.add(key)
    result["question_details"] = unique
    result["field_inspection_questions"] = [
        f"[{q['type']}] {q['question']}" for q in unique
    ]

def _analyze_company_data(company_data: dict, inspection_rows: list[dict] | None = None) -> dict:
    if not company_data or (not company_data.get("rows") and not company_data.get("raw_text")):
        return _empty_result(company_data.get("company_name") if company_data else None,
                             "분석할 기업자료가 비어 있습니다.")
    result = _fallback_analysis(company_data)
    if os.getenv("OPENAI_API_KEY"):
        try:
            result = _merge_ai(result, _run_ai(company_data))
        except Exception as exc:  # AI 장애가 Streamlit 앱으로 전파되지 않도록 fallback 유지
            result["errors"].append(f"AI 호출 실패, 규칙 기반 결과로 대체: {type(exc).__name__}: {exc}")
    _finalize_questions(result, company_data, inspection_rows)
    return result

def run_company_analysis(text: str) -> dict:
    """PDF 등에서 추출한 텍스트를 분석하는 기존 진입점."""
    if not isinstance(text, str) or not text.strip():
        return _empty_result(error="입력 텍스트가 비어 있거나 문자열이 아닙니다.")
    return _analyze_company_data(_text_to_records(text))

def load_company_data_from_excel(file_path: str, sheet_name: str) -> dict:
    """지정 시트를 읽어 기업별 구조화 자료로 반환. 실제 열 이름만 사용한다."""
    if pd is None:
        return {"status": "error", "errors": ["엑셀 읽기에는 pandas와 openpyxl이 필요합니다."]}
    path = Path(file_path)
    if not path.exists():
        return {"status": "error", "errors": [f"파일을 찾을 수 없습니다: {file_path}"]}
    try:
        book = pd.ExcelFile(path)
        if sheet_name not in book.sheet_names:
            return {"status": "error", "errors": [f"시트 '{sheet_name}'가 없습니다. 실제 시트: {book.sheet_names}"],
                    "available_sheets": book.sheet_names}
        df = pd.read_excel(book, sheet_name=sheet_name, dtype=object).fillna("")
        rows = df.to_dict(orient="records")
        companies: dict[str, dict] = {}
        for raw in rows:
            row = {str(k): _clean(v) for k, v in raw.items()}
            company = row.get("기업", "") or "기업명 확인 불가"
            entry = companies.setdefault(company, {
                "company_name": company, "source_sheet": sheet_name,
                "source_columns": [str(c) for c in df.columns],
                "rows": [], "inspection_rows": []
            })
            entry["rows"].append(row)
        # 분석 시트를 읽을 때 현장실사 시트가 실제 존재하면 자동 연결
        if sheet_name == ANALYSIS_SHEET and INSPECTION_SHEET in book.sheet_names:
            idf = pd.read_excel(book, sheet_name=INSPECTION_SHEET, dtype=object).fillna("")
            for raw in idf.to_dict(orient="records"):
                row = {str(k): _clean(v) for k, v in raw.items()}
                company = row.get("기업", "") or "기업명 확인 불가"
                if company in companies:
                    companies[company]["inspection_rows"].append(row)
        return {
            "status": "success", "file_name": path.name, "sheet_name": sheet_name,
            "available_sheets": book.sheet_names, "columns": [str(c) for c in df.columns],
            "row_count": len(df), "companies": companies, "errors": []
        }
    except Exception as exc:
        return {"status": "error", "errors": [f"엑셀 읽기 실패: {type(exc).__name__}: {exc}"]}

def run_company_analysis_from_excel(file_path: str, sheet_name: str,
                                    company_name: str | None = None) -> dict:
    """엑셀 자료 분석. company_name 미지정 시 기업별 결과를 모두 반환한다."""
    loaded = load_company_data_from_excel(file_path, sheet_name)
    if loaded.get("status") != "success":
        return {"status": "error", "errors": loaded.get("errors", []),
                "sheet_name": sheet_name, "company_results": {}}
    companies = loaded["companies"]
    if company_name:
        if company_name not in companies:
            return {"status": "error", "errors": [f"'{company_name}' 기업 자료가 시트에 없습니다."],
                    "company_results": {}}
        selected = {company_name: companies[company_name]}
    else:
        selected = companies
    results = {}
    for name, data in selected.items():
        # 현장실사 시트를 직접 읽는 경우 질문 자료로 활용하고, 분석 내용은 해당 시트의 실제 행만 사용
        if sheet_name == INSPECTION_SHEET:
            data["inspection_rows"] = data["rows"]
            data["rows"] = []
        result = _analyze_company_data(data, data.get("inspection_rows", []))
        results[name] = result
    if company_name:
        return results[company_name]
    return {
        "status": "success", "source_file": loaded["file_name"],
        "source_sheet": sheet_name, "available_sheets": loaded["available_sheets"],
        "company_results": results, "errors": []
    }

# 요청서에 기재된 개별 함수: 단독 호출 시에도 입력 텍스트 근거만 활용한다.
def extract_company_info(text: str) -> dict:
    return run_company_analysis(text).get("company_info", {})

def analyze_products_services(text: str) -> str:
    return run_company_analysis(text).get("business_analysis", {}).get("products_services", "자료에서 확인되지 않음")

def analyze_business_model(text: str) -> str:
    return run_company_analysis(text).get("business_analysis", {}).get("business_model", "자료에서 확인되지 않음")

def analyze_technology(text: str) -> str:
    return run_company_analysis(text).get("business_analysis", {}).get("technology", "자료에서 확인되지 않음")

def analyze_market(text: str) -> str:
    return run_company_analysis(text).get("business_analysis", {}).get("market", "자료에서 확인되지 않음")

def analyze_growth_prospects(text: str) -> str:
    return run_company_analysis(text).get("business_analysis", {}).get("growth_prospects", "자료에서 확인되지 않음")

def identify_company_risks(analysis: dict) -> list:
    return analysis.get("risk_factors", []) if isinstance(analysis, dict) else []

def generate_inspection_questions(analysis: dict, risks: list) -> list:
    """기존 분석 결과를 바탕으로 한 질문. 기업자료 원문이 없는 경우 위험 항목에서만 질문한다."""
    questions = []
    for risk in risks or []:
        if isinstance(risk, dict):
            item = risk.get("item", "위험요인")
            evidence = risk.get("evidence", "")
            questions.append({
                "category": item,
                "question": f"{item}과 관련하여 실제 발생 현황, 재무적 영향 및 대응 실적을 확인할 수 있는 자료를 제시해 주시겠습니까?",
                "purpose": "위험요인의 실제 영향 및 대응 수준 확인",
                "related_risk": evidence
            })
    return questions
