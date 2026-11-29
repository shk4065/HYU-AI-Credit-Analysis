import os
import hashlib
import json
import streamlit as st
from supabase_client import get_supabase_client
from analysis_modules.company_analysis import run_company_analysis
from analysis_modules.c_review import ASSESSMENT_CRITERIA
# Streamlit pulls GitHub updates without always restarting its Python process.
# Explicitly refresh these pure modules to avoid using stale imported functions.
import importlib
import analysis_modules.financial_autofill as financial_autofill
import financial_entry_ui
# Reload only on a version mismatch. Reloading on every Streamlit widget
# rerun could interfere with concurrent app sessions.
if getattr(financial_entry_ui, "FINANCIAL_UI_VERSION", None) != "2026-11-29-dart-three-year-v5":
    importlib.reload(financial_autofill)
    importlib.reload(financial_entry_ui)

def _gemini_settings():
    """Streamlit Secrets를 우선 사용해 현재 설정을 일관되게 적용합니다."""
    key = str(st.secrets.get("GEMINI_API_KEY", "") or os.getenv("GEMINI_API_KEY", "")).strip()
    model = str(st.secrets.get("GEMINI_MODEL", "") or os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")).strip()
    return key, model or "gemini-2.5-flash-lite"

def _gemini_diagnostic_error(exc):
    """오류 내용을 API 키나 요청 데이터 없이 안전하게 요약합니다."""
    status = getattr(exc, "status_code", None)
    code = str(status) if status is not None else "확인 불가"
    if status == 429:
        reason = "요청이 제한되었습니다. 프로젝트의 모델별 RPM/TPM/RPD 및 일시적 제한을 확인해 주세요."
    elif status == 404:
        reason = "해당 API 경로에서 요청 모델을 찾을 수 없습니다. 아래 모델 목록을 확인해 주세요."
    elif status in (401, 403):
        reason = "API 키 또는 프로젝트의 모델 접근 권한을 확인해 주세요."
    elif status == 503:
        reason = "Gemini 서비스가 일시적으로 응답하지 않습니다."
    else:
        reason = "서버 로그에서 오류를 확인해 주세요."
    detail = ""
    try:
        response = getattr(exc, "response", None)
        payload = response.json() if response is not None else {}
        error = payload.get("error", {}) if isinstance(payload, dict) else {}
        message = error.get("message", "") if isinstance(error, dict) else ""
        if isinstance(message, str):
            # 외부 API의 메시지에 키가 포함되는 예외 상황까지 대비합니다.
            secret, _ = _gemini_settings()
            detail = message.replace(secret, "[REDACTED]")[:700] if secret else message[:700]
    except Exception:
        pass
    return f"{type(exc).__name__} (HTTP {code}): {reason}" + (f" 상세 사유: {detail}" if detail else "")


st.title("② 기업분석 결과")
if st.session_state.get("access_mode") == "guest":
    st.info("비로그인 체험 중: AI 분석 결과는 현재 세션에서만 유지되며 DB에 저장할 수 없습니다.")
st.caption("기업 기본정보, 재무 분석 및 사업 분석 결과를 확인합니다.")

is_guest = st.session_state.get("access_mode") == "guest"
supabase = None if is_guest else get_supabase_client()
company_data = st.session_state.get("company_data", {})
financial_data = st.session_state.get("financial_data", {})
company_info = company_data.get("company_info", {})
company_id = st.session_state.get("company_id", company_data.get("company_id"))

financial_result = st.session_state.get("financial_analysis_result", {})
company_result = st.session_state.get("company_analysis_result", {})

# Supabase에서 최신 분석 결과 불러오기
if company_id and not is_guest:
    try:
        if not financial_result:
            response = (supabase.table("financial_analyses")
                .select("analysis_data").eq("company_id", company_id)
                .order("created_at", desc=True).limit(1).execute())
            if response.data:
                financial_result = response.data[0]["analysis_data"]
                st.session_state["financial_analysis_result"] = financial_result

        if not company_result:
            response = (supabase.table("company_analyses")
                .select("analysis_data").eq("company_id", company_id)
                .order("created_at", desc=True).limit(1).execute())
            if response.data:
                company_result = response.data[0]["analysis_data"]
                st.session_state["company_analysis_result"] = company_result
    except Exception as e:
        st.error("저장된 분석 결과를 불러오지 못했습니다.")
        st.exception(e)

# 기업 기본정보
st.subheader("① 기업 기본정보")
if company_info:
    col1, col2 = st.columns(2)
    with col1:
        st.write("**기업명**")
        st.write(company_info.get("company_name") or "미입력")
        st.write("**업종**")
        st.write(company_info.get("industry") or "미입력")
    with col2:
        st.write("**설립일**")
        st.write(company_info.get("establishment_date") or "미입력")
        st.write("**직원 수**")
        st.write(company_info.get("employee_count") or "미입력")
else:
    st.info("기업자료 업로드 화면에서 기업정보를 먼저 저장해 주세요.")

st.divider()

# 재무 분석 결과 (B 담당)
st.subheader("② 재무 분석 결과")
st.caption("B팀의 재무비율·위험요인 계산 모듈을 연결했습니다. 입력·계산 결과는 별도 저장 버튼을 누르기 전까지 DB에 저장되지 않습니다.")
st.caption("실행 중인 재무 자동 추출 버전: " + str(
    getattr(financial_entry_ui, "FINANCIAL_UI_VERSION", "이전 버전")
))
financial_entry_ui.render_financial_entry(company_id, company_info.get("company_name", ""))
if financial_result:
    indicators = financial_result.get("indicators", {})
    col1, col2 = st.columns(2)
    with col1:
        st.metric("매출액 증가율",
            f"{indicators.get('revenue_growth_rate')}%" if indicators.get("revenue_growth_rate") is not None else "분석 자료 없음")
        st.metric("영업이익률",
            f"{indicators.get('operating_margin')}%" if indicators.get("operating_margin") is not None else "분석 자료 없음")
    with col2:
        st.metric("부채비율",
            f"{indicators.get('debt_ratio')}%" if indicators.get("debt_ratio") is not None else "분석 자료 없음")
        st.metric("유동비율",
            f"{indicators.get('current_ratio')}%" if indicators.get("current_ratio") is not None else "분석 자료 없음")

    if financial_result.get("source") == "user_reviewed_financial_values":
        years = financial_result.get("financial_years", [])
        year_label = " / ".join(map(str, years))
        st.caption(f"입력 출처: 담당자가 확인한 재무 수치 · 회계연도: {year_label} · 단위: {financial_result.get('unit', '미확인')} · 자동 추출값 확정 아님")
    st.write("**재무 위험요인**")
    risks = financial_result.get("risk_factors", [])
    if risks:
        for item in risks:
            if isinstance(item, dict):
                st.write(f"- {item.get('item', '항목')}: {item.get('result', '확인 필요')}")
                if item.get("reason"):
                    st.caption(str(item["reason"]))
            else:
                st.write(f"- {item}")
    else:
        st.caption("입력된 수치에서 규칙 기반 위험 신호가 확인되지 않았습니다. 재무상태가 안전하다는 뜻은 아닙니다.")
    st.write("**추가 확인사항**")
    checks = financial_result.get("additional_checks", [])
    if checks:
        for item in checks:
            st.write(f"- {item}")
    else:
        st.caption("추가 확인사항이 자동 생성되지 않았습니다.")

    if not is_guest:
        st.caption("저장 버튼을 누르면 현재 로그인 계정의 선택 기업에만 결과를 저장합니다. 기존 분석 행은 삭제하거나 수정하지 않습니다.")
    if st.button("재무분석 결과 Supabase에 저장", disabled=is_guest):
        if not company_id:
            st.warning("먼저 기업자료 업로드 화면에서 기업을 저장해 주세요.")
        else:
            try:
                supabase.table("financial_analyses").insert({
                    "company_id": company_id, "analysis_data": financial_result
                }).execute()
                st.success("재무분석 결과가 저장되었습니다.")
            except Exception as e:
                st.error("재무분석 결과 저장에 실패했습니다.")
                st.exception(e)
else:
    st.info("재무분석 결과가 없습니다. 위 입력창에서 원본 수치를 확인한 뒤 B 재무분석을 실행해 주세요.")

st.divider()

# C 담당자의 기업분석 실행
st.subheader("③ 기업 사업 분석 결과")
st.caption("업로드한 PDF에서 추출한 텍스트를 C 담당자의 기업분석 모듈로 분석합니다.")

documents = company_data.get("documents", [])
source_text = "\n\n".join(
    f"자료명: {doc.get('file_name', '이름 없음')}\n{doc.get('text', '')}"
    for doc in documents if doc.get("text", "").strip()
)

gemini_key, gemini_model = _gemini_settings()
api_key_configured = bool(gemini_key)
st.caption(f"현재 설정된 Gemini 모델: `{gemini_model}`")
if api_key_configured:
    st.info("Gemini API 키가 설정되어 있습니다. API 실패 시 분석 결과가 저장되지 않습니다.")
else:
    st.warning("Gemini API 키가 등록되지 않았습니다. Streamlit Secrets에 GEMINI_API_KEY를 등록해 주세요.")

with st.expander("Gemini 연결 진단 (모델 목록 및 테스트)"):
    st.caption("API 키 값은 화면에 표시하지 않습니다. 모델 목록 조회는 기업 문서를 전송하지 않습니다.")
    if st.button("사용 가능한 Gemini 모델 조회", disabled=not api_key_configured):
        try:
            from openai import OpenAI
            client = OpenAI(api_key=gemini_key, base_url="https://generativelanguage.googleapis.com/v1beta/openai/", timeout=20, max_retries=0)
            models = client.models.list()
            names = sorted(str(item.id) for item in models.data if getattr(item, "id", None))
            st.write(f"조회된 모델 수: {len(names)}")
            st.write(f"현재 설정 모델: `{gemini_model}`")
            if gemini_model in names or ("models/" + gemini_model) in names:
                st.success("현재 모델이 API 모델 목록에 있습니다.")
            else:
                st.warning("현재 설정 모델이 목록에서 확인되지 않았습니다.")
            st.code("\n".join(names[:100]) if names else "모델 목록이 비어 있습니다.", language="text")
        except Exception as exc:
            st.error(_gemini_diagnostic_error(exc))
    st.caption("아래 테스트는 짧은 메시지 한 번만 전송하며 API 요청 한도를 사용합니다.")
    if st.button("현재 모델 최소 호출 테스트", disabled=not api_key_configured):
        try:
            from openai import OpenAI
            client = OpenAI(api_key=gemini_key, base_url="https://generativelanguage.googleapis.com/v1beta/openai/", timeout=30, max_retries=0)
            response = client.chat.completions.create(
                model=gemini_model, messages=[{"role": "user", "content": "한국어로 연결 성공이라고만 답해주세요."}],
                max_tokens=32,
            )
            st.success(f"Gemini 호출 성공 (모델: {response.model})")
        except Exception as exc:
            st.error(_gemini_diagnostic_error(exc))

# The C analysis is only refreshed when explicitly requested; reusing an old
# C result does NOT incorporate B financial ratios entered later.
financial_hash = hashlib.sha256(
    json.dumps(financial_result if isinstance(financial_result, dict) else {},
               sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
).hexdigest()
if company_result and financial_result and (
    company_result.get("financial_context_fingerprint") != financial_hash
):
    st.warning("현재 재무분석 결과와 기존 기업분석 결과의 연계 여부가 확인되지 않습니다. "
               "새 재무 수치를 C 분석에 반영하려면 아래 '기존 결과 무시하고 다시 분석'을 선택해 주세요. "
               "재분석을 누르기 전에는 저장된 기존 결과를 유지합니다.")
st.caption("저장된 기업분석 결과가 있으면 기본적으로 재사용합니다. 다시 분석할 때만 Gemini API가 호출됩니다.")
force_analysis = st.checkbox("기존 결과 무시하고 다시 분석 (Gemini 토큰 사용 가능)", value=False)
if st.button("기업분석 실행", type="primary", disabled=not bool(source_text.strip()) and (not company_result or force_analysis)):
    if company_result and not force_analysis:
        st.info("기존 기업분석 결과를 재사용했습니다. Gemini API를 호출하지 않았습니다.")
    else:
        try:
            # Streamlit Secrets에 API 키가 설정된 경우에만 환경변수로 전달합니다.
            os.environ["GEMINI_API_KEY"] = gemini_key
            os.environ["GEMINI_MODEL"] = gemini_model
            # B 재무 결과를 실제 C API 입력에 전달합니다. 새 결과에서만
            # fingerprint를 기록하므로 예전 결과를 최신 수치 반영 결과로 오인하지 않습니다.
            result = run_company_analysis(source_text, financial_context=financial_result if isinstance(financial_result, dict) else None)
            if result.get("status") == "success":
                result["financial_context_fingerprint"] = financial_hash
                if result.get("analysis_mode") == "gemini":
                    st.session_state["company_analysis_result"] = result
                    company_result = result
                    st.success("생성형 AI 기업분석이 완료되었습니다.")
                else:
                    st.warning("Gemini 분석이 실행되지 않았습니다. 아래 오류를 확인해 주세요.")
                    for message in result.get("errors", []):
                        st.warning(message)
                    company_result = None
            else:
                st.error("AI 분석이 완료되지 않았습니다. 아래 오류를 확인한 뒤 다시 시도해 주세요.")
                for message in result.get("errors", []):
                    st.warning(message)
                company_result = None
        except Exception as e:
            st.error("기업분석 실행 중 오류가 발생했습니다.")
            st.exception(e)
    
if not source_text.strip():
    st.info("분석하려면 먼저 업로드 화면에서 PDF를 업로드하고 '기업정보 및 자료 저장'을 눌러 주세요.")

# 결과 출력
company_result = st.session_state.get("company_analysis_result", company_result)
if company_result:
    st.caption(f"분석 방식: {company_result.get('analysis_mode', '확인 불가')}")
    if company_result.get("analysis_mode") == "gemini":
        st.success("생성형 AI 분석 결과입니다.")
    else:
        st.info("현재 결과는 키워드 기반 분석입니다. AI 해석 결과로 간주하지 마세요.")
    if company_result.get("errors"):
        for error in company_result["errors"]:
            st.warning(error)

    if company_result.get("test_data_notice"):
        st.info(company_result["test_data_notice"])

    # C팀의 다섯 평가 기준은 문서에 근거한 판단 기준이며 자동 판정점수가 아닙니다.
    with st.expander("C팀 기업분석 평가 기준 (5개 항목)"):
        for spec in ASSESSMENT_CRITERIA.values():
            st.write(f"**{spec['label']}** — {spec['focus']}")
            st.caption(f"강점 판단: {spec['strength']} / 보완·검증: {spec['caution']}")
        st.caption("이 기준은 평가 관점이지 기업의 실제 강점·약점이 확인되었다는 의미가 아닙니다.")

    details = company_result.get("assessment_details", {})
    if isinstance(details, dict) and details:
        st.subheader("C팀 기준 기반 강점·보완요인")
        for key, spec in ASSESSMENT_CRITERIA.items():
            item = details.get(key)
            if not isinstance(item, dict):
                continue
            st.write(f"**{spec['label']}**")
            st.write(f"확인된 강점: {item.get('strength') or '자료에서 확인되지 않음'}")
            st.write(f"보완·검증 요인: {item.get('caution') or '자료에서 확인되지 않음'}")
            if item.get("evidence"):
                st.caption("자료 근거: " + str(item["evidence"]))

    business_analysis = company_result.get("business_analysis", {})
    analysis_labels = {
        "products_services": "제품 및 서비스",
        "business_model": "사업모델",
        "technology": "기술 경쟁력",
        "market": "시장 및 경쟁환경",
        "growth_prospects": "성장 가능성"
    }
    for key, label in analysis_labels.items():
        st.write(f"**{label}**")
        st.write(business_analysis.get(key) or "분석 자료 없음")

    st.write("**사업 위험요인 (자료에 근거한 구조적 위험)**")
    risks = company_result.get("risk_factors", [])
    if risks:
        for item in risks:
            if isinstance(item, dict):
                st.write(f"- {item.get('item', '위험요인')}: {item.get('reason', '')}")
                if item.get("evidence"):
                    st.caption(f"근거: {item['evidence']}")
            else:
                st.write(f"- {item}")
    else:
        st.write("확인된 위험요인이 없습니다. 자료가 충분하다는 의미는 아닙니다.")

    verifications = company_result.get("document_verifications", [])
    st.write("**자료 검증사항 (증빙 및 사실관계 확인 필요)**")
    if verifications:
        for item in verifications:
            if isinstance(item, dict):
                st.write(f"- {item.get('item') or '확인사항'}: {item.get('reason') or '원문 확인 필요'}")
                if item.get("evidence"):
                    st.caption("자료 근거: " + str(item["evidence"]))
            elif str(item).strip():
                st.write("- " + str(item))
    else:
        st.caption("별도로 분리된 자료 검증사항이 없습니다. 기존 저장 결과는 구분 필드가 없을 수 있습니다.")

    if company_result.get("additional_documents"):
        st.write("**추가 요청자료**")
        for item in company_result["additional_documents"]:
            st.write(f"- {item}")
    st.write("**현장실사 확인 질문**")
    for item in company_result.get("field_inspection_questions", []):
        if isinstance(item, dict):
            st.write(f"- {item.get('question', '')}")
        else:
            st.write(f"- {item}")

    if st.button("기업분석 결과 Supabase에 저장", disabled=is_guest):
        if not company_id:
            st.warning("먼저 기업자료 업로드 화면에서 기업을 저장해 주세요.")
        else:
            try:
                supabase.table("company_analyses").insert({
                    "company_id": company_id, "analysis_data": company_result
                }).execute()
                st.success("기업분석 결과가 저장되었습니다.")
            except Exception as e:
                st.error("기업분석 결과 저장에 실패했습니다.")
                st.exception(e)
else:
    st.info("아직 기업분석 결과가 없습니다. 위의 '기업분석 실행' 버튼을 눌러 주세요.")

st.divider()

with st.expander("업로드한 기업자료 확인"):
    if documents:
        for document in documents:
            st.write(f"**파일명:** {document.get('file_name', '이름 없음')}")
            st.write(f"**문서 종류:** {document.get('document_type', 'unknown')}")
    else:
        st.write("저장된 문서가 없습니다.")
