import streamlit as st
from ui_design import notice_card, secondary_note
from datetime import datetime, date
import hashlib
import json
from analysis_modules.review_opinion import generate_review_opinion
from analysis_modules.report_quality import (
    financial_basis_note, employee_reference_note,
    stale_opinion_note, quality_warnings,
)
from analysis_modules.c_review import ASSESSMENT_CRITERIA, build_inspection_report_section, is_rubric_caution_echo
from analysis_modules.report_exporter import (
    generate_docx_bytes,
    generate_pdf_bytes,
    generate_hwpx_bytes,
)
from analysis_modules.dart_company_profile import (
    normalized_corp_name, fetch_company_basics, merge_missing_company_fields,
)
from supabase_client import get_supabase_client

is_guest = st.session_state.get("access_mode") == "guest"
st.title("④ 보고서 출력")
if is_guest:
    st.caption("비로그인 체험 · 보고서 다운로드 가능 · 온라인 저장 안 함")
st.caption("기업분석 및 현장실사 결과를 종합하여 검토보고서 초안을 작성합니다.")

# 저장된 데이터 불러오기
company_data = st.session_state.get("company_data", {})
company_info = company_data.get("company_info", {})

financial_result = st.session_state.get(
    "financial_analysis_result", {}
)
company_result = st.session_state.get(
    "company_analysis_result", {}
)
inspection_result = st.session_state.get(
    "inspection_results", {}
)


def _display_basic(value):
    """Never render database NULL/None as a literal in report text."""
    if value is None or not str(value).strip() or str(value).strip().lower() in ("none", "null"):
        return "미입력"
    return str(value).strip()


# Only fill report blanks from a DART corporation explicitly verified
# during this user's current company selection. Never cross company boundaries,
# and never write to Supabase from the report preview.
report_scope = st.session_state.get("company_id") or company_data.get("company_id")
verified_corp = st.session_state.get(f"dart_verified_corp_{report_scope}")
verified_match = bool(
    isinstance(verified_corp, dict)
    and normalized_corp_name(company_info.get("company_name"))
    and normalized_corp_name(verified_corp.get("corp_name"))
    == normalized_corp_name(company_info.get("company_name"))
    and str(verified_corp.get("corp_code") or "").isdigit()
    and len(str(verified_corp["corp_code"])) == 8
)
missing_report_basics = any(
    _display_basic(company_info.get(field)) == "미입력"
    for field in ("industry", "establishment_date")
)
if missing_report_basics and verified_match:
    st.info("DART에서 선택한 기업의 업종·설립일을 다시 확인할 수 있습니다. 기존 입력값은 덮어쓰지 않습니다.")
    if st.button("DART에서 업종·설립일 다시 가져오기", key=f"report_dart_basics_{report_scope}",
                 use_container_width=True):
        api_key = str(st.secrets.get("DART_API_KEY", "") or "").strip()
        if not api_key:
            st.warning("DART 인증키가 설정되지 않아 재조회할 수 없습니다.")
        else:
            try:
                with st.spinner("DART 기업개황 확인 중..."):
                    official = fetch_company_basics(
                        api_key, str(verified_corp["corp_code"]),
                        str(company_info["company_name"]), date.today().year - 1,
                    )
                updated = merge_missing_company_fields(company_info, official)
                if any(
                    _display_basic(updated.get(field)) != _display_basic(company_info.get(field))
                    for field in ("industry", "establishment_date")
                ):
                    company_data["company_info"] = updated
                    st.session_state["company_data"] = company_data
                    st.session_state[f"dart_overview_retrieved_at_{report_scope}"] = date.today().isoformat()
                    st.rerun()
                else:
                    st.warning("공식 DART 기업개황에서도 비어 있는 업종·설립일을 확인하지 못했습니다. 기업 기본정보 수정 화면에서 원문을 확인한 뒤 입력해 주세요.")
            except (ValueError, TypeError, KeyError):
                st.warning("DART 기업 기본정보를 가져오지 못했습니다. 기업 기본정보 수정 화면에서 확인해 주세요.")
elif missing_report_basics:
    st.caption("DART 법인 고유번호를 확인할 수 없는 상태입니다. 분석 화면의 '기업 기본정보 보기'에서 DART 재조회를 진행하거나 직접 수정해 주세요.")

company_name = _display_basic(company_info.get("company_name"))
industry_label = _display_basic(company_info.get("industry"))
establishment_label = _display_basic(company_info.get("establishment_date"))
employee_label = _display_basic(company_info.get("employee_count"))

st.subheader("① 보고서 기본정보")
with st.container(border=True):
    st.markdown("**기업명**")
    st.write(company_name)
    st.markdown("**업종**")
    st.write(industry_label)
    st.markdown("**설립일**")
    st.write(establishment_label)

if industry_label == "미입력" or establishment_label == "미입력":
    st.warning("선택한 기업의 업종 또는 설립일이 미입력입니다. DART 재조회 또는 원문 확인 후 직접 입력해 주세요. 확인되지 않은 값은 임의로 채우지 않습니다.")
    if not is_guest:
        st.page_link("app_pages/companies.py", label="저장된 기업 기본정보 수정하기", icon="✏️")
        st.page_link("app_pages/analysis.py", label="DART 기업 기본정보 다시 조회하기", icon="🔄")
    else:
        st.caption("DART 기업개황을 다시 확인하거나 기업자료 입력 화면에서 기본정보를 보완해 주세요.")

st.divider()

st.subheader("② AI 종합 검토의견 초안")
if company_result.get("outage_limited"):
    st.warning("AI 기업분석 미완료 · 원문 기반 제한 분석 및 실사 자료를 이용한 수동 검토 초안입니다.")
st.caption("분석 결과와 현장실사 기록을 바탕으로 초안을 작성합니다. 최종 판단은 이용자가 확인해 주세요.")
company_id = st.session_state.get("company_id") or company_data.get("company_id")
if not company_id:
    st.info("왼쪽 사이드바에서 저장된 기업을 선택해 주세요.")
    st.stop()

# 선택한 기업의 현장실사 기록만 보고서에 반영합니다.
if not isinstance(inspection_result, dict) or inspection_result.get("company_scope") != str(company_id):
    inspection_result = {}
if not inspection_result and not is_guest:
    try:
        response = (get_supabase_client().table("inspection_results")
                    .select("inspection_data").eq("company_id", company_id)
                    .order("created_at", desc=True).limit(1).execute())
        if response.data:
            inspection_result = response.data[0].get("inspection_data") or {}
            inspection_result["company_scope"] = str(company_id)
            st.session_state["inspection_results"] = inspection_result
    except Exception as exc:
        st.warning(f"현장실사 결과 조회 실패 ({type(exc).__name__}). 보고서에는 미확인으로 표시됩니다.")

company_scope = company_id or company_name
opinion_key = f"review_opinion_{company_scope}"
editor_key = f"review_opinion_editor_{company_scope}"
hash_key = f"review_opinion_hash_{company_scope}"
loaded_key = f"review_opinion_loaded_{company_scope}"
input_payload = [company_info, financial_result, company_result, inspection_result]
input_hash = hashlib.sha256(
    json.dumps(input_payload, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")
).hexdigest()

# 세션당 한 번만 조회합니다. 조회는 Gemini 토큰을 사용하지 않습니다.
if company_id and not is_guest and not st.session_state.get(loaded_key):
    try:
        result = (get_supabase_client().table("review_opinions")
                  .select("opinion_data").eq("company_id", company_id)
                  .order("created_at", desc=True).limit(1).execute())
        if result.data:
            record = result.data[0]["opinion_data"] or {}
            if not st.session_state.get(opinion_key):
                st.session_state[opinion_key] = record.get("text", "")
                st.session_state[editor_key] = record.get("text", "")
                st.session_state[hash_key] = record.get("input_hash", "")
            st.success("Supabase에 저장된 종합 검토의견을 불러왔습니다.")
        st.session_state[loaded_key] = True
    except Exception:
        st.warning("종합 검토의견 DB 조회가 불가능합니다. 테이블과 권한 설정을 확인해 주세요. 기존 세션 내용은 유지됩니다.")

has_opinion = bool(st.session_state.get(opinion_key))
cached_opinion = has_opinion and st.session_state.get(hash_key) == input_hash
if has_opinion:
    st.success("저장된 검토의견을 사용할 수 있습니다.")
    if not cached_opinion:
        st.warning("현재 입력자료와 저장된 의견 생성 당시 자료가 다릅니다. 내용을 확인한 뒤 필요할 때만 다시 생성하세요.")
report_backup_key = str(st.secrets.get("GROQ_API_KEY", "") or "").strip()
report_backup_model = str(st.secrets.get("GROQ_BACKUP_MODEL", "openai/gpt-oss-120b") or "openai/gpt-oss-120b").strip()
report_backup_consent = False
if report_backup_key:
    report_backup_consent = st.checkbox("Gemini 장애 시 검토자료·실사 기록의 Groq 예비 분석에 동의합니다.", value=False, key=f"report_backup_consent_{company_scope}")
force_opinion = st.checkbox("새 검토의견 작성하기 (AI 사용량 발생 가능)", value=False)
if st.button("AI 종합 검토의견 생성", type="primary", disabled=bool(company_result.get("outage_limited"))):
    if has_opinion and not force_opinion:
        st.info("기존 의견을 재사용했습니다. Gemini API 호출 없음.")
    elif not company_result.get("business_analysis"):
        st.warning("기업분석 결과가 없습니다. 기업분석을 먼저 실행하거나 불러와 주세요.")
    else:
        try:
            import os
            if "GEMINI_API_KEY" in st.secrets:
                os.environ["GEMINI_API_KEY"] = st.secrets["GEMINI_API_KEY"]
            with st.spinner("종합 검토의견을 작성하고 있습니다..."):
                new_opinion = generate_review_opinion(company_info, financial_result, company_result, inspection_result,
                    backup_key=report_backup_key if report_backup_consent else "", backup_model=report_backup_model)
                st.session_state[opinion_key] = new_opinion
                st.session_state[editor_key] = new_opinion
                st.session_state[hash_key] = input_hash
            st.success("AI 종합 검토의견 초안이 생성되었습니다. 영구 보관하려면 아래 저장 버튼을 누르세요.")
        except Exception as exc:
            st.error(f"AI 검토의견 생성 실패: {type(exc).__name__}. 배포 로그를 확인해 주세요.")

opinion = st.text_area(
    "종합 검토의견 수정",
    value=st.session_state.get(opinion_key, "담당자가 기업자료, 재무 분석, 사업 분석 및 현장실사 결과를 종합적으로 검토하여 최종 의견을 작성해야 합니다."),
    height=210,
    key=editor_key,
)
if st.button("종합 검토의견 Supabase에 저장", disabled=is_guest):
    if not company_id:
        st.warning("기업 고유 ID를 먼저 선택해 주세요.")
    elif not opinion.strip():
        st.warning("저장할 검토의견을 입력해 주세요.")
    else:
        try:
            db = get_supabase_client()
            latest = (db.table("review_opinions").select("opinion_data")
                      .eq("company_id", company_id)
                      .order("created_at", desc=True).limit(1).execute())
            previous = (latest.data[0].get("opinion_data") or {}) if latest.data else {}
            if previous.get("text") == opinion:
                st.info("동일한 검토의견이 이미 Supabase에 저장되어 있습니다. 중복 저장하지 않았습니다.")
            else:
                db.table("review_opinions").insert({
                    "company_id": company_id,
                    "opinion_data": {"text": opinion, "input_hash": st.session_state.get(hash_key, input_hash), "edited": True}
                }).execute()
                st.success("종합 검토의견을 Supabase에 저장했습니다. 재접속 시 복원할 수 있습니다.")
            st.session_state[opinion_key] = opinion
            st.session_state[loaded_key] = True
        except Exception as exc:
            st.error(f"DB 저장 실패: {type(exc).__name__}. review_opinions 테이블 및 권한을 확인해 주세요.")
            st.caption("저장에 실패해도 현재 화면의 내용은 유지됩니다.")

st.divider()

# 보고서 내용 구성
indicators = financial_result.get("indicators", {})
business = company_result.get("business_analysis", {})


def list_text(items, empty_message="분석 결과 없음"):
    """분석 결과의 문자열·구조화된 위험요인을 보고서 문장으로 변환합니다."""
    if not items:
        return "- " + empty_message
    if isinstance(items, (str, dict)):
        items = [items]

    lines = []
    for item in items:
        if isinstance(item, dict):
            title = item.get("item") or item.get("title") or item.get("risk") or "확인 필요 사항"
            reason = item.get("reason") or item.get("description") or ""
            evidence = item.get("evidence") or ""
            lines.append(f"- {title}")
            if reason:
                lines.append(f"  내용: {reason}")
            if evidence:
                lines.append(f"  확인 근거 및 필요사항: {evidence}")
            if item.get("verification_needed"):
                lines.append("  검증 상태: 추가 확인 필요")
        elif str(item).strip():
            lines.append(f"- {item}")
    return "\n".join(lines) if lines else "- " + empty_message


def assessment_details_text(details):
    if not isinstance(details, dict) or not details:
        return "5개 항목의 세부 강점·보완 근거는 저장된 분석에 없습니다. 자료를 확인해 주세요."
    lines = []
    for key, spec in ASSESSMENT_CRITERIA.items():
        item = details.get(key)
        if not isinstance(item, dict):
            continue
        lines.append(f"{spec['label']}")
        lines.append(f"  확인된 강점: {item.get('strength') or '자료에서 확인되지 않음'}")
        caution = str(item.get("caution") or "").strip()
        if is_rubric_caution_echo(key, caution):
            lines.append("  기업별 확인된 약점: 이 평가 기준만으로는 확인되지 않음")
            lines.append(f"  일반 검증 예시(미확인): {caution}")
            lines.append(f"  강점 관련 자료 근거: {item.get('evidence') or '자료에서 확인되지 않음'}")
        else:
            lines.append(f"  보완·검증 요인: {caution or '자료에서 확인되지 않음'}")
            lines.append(f"  자료 근거: {item.get('evidence') or '자료에서 확인되지 않음'}")
    return "\n".join(lines) if lines else "세부 평가자료 없음"


def format_indicator_percent(value):
    """Show a financial ratio with its percent unit in the downloaded report."""
    if value is None or value == "" or value == "분석 자료 없음":
        return "분석 자료 없음"
    if isinstance(value, bool):
        return "분석 자료 없음"
    if isinstance(value, (int, float)):
        return f"{value:.2f}%"
    string = str(value).strip()
    if not string:
        return "분석 자료 없음"
    return string if string.endswith("%") else string + "%"


report_text = f"""
AI 기업진단 지원 서비스
기업 검토보고서 초안

작성일: {datetime.now().strftime("%Y-%m-%d")}
기업명: {company_name}

1. 기업 기본정보
업종: {industry_label}
설립일: {establishment_label}
직원 수: {employee_label}
직원 수 기준일: {employee_reference_note(company_info)}

2. 재무 분석 결과
재무 수치 출처·연도: {financial_basis_note(financial_result)}
※ 연결/별도 기준, 원본 금액, 회계연도와 AI 해석은 담당자가 원본 자료와 대조해야 합니다.
매출액 증가율: {format_indicator_percent(indicators.get("revenue_growth_rate"))}
영업이익률: {format_indicator_percent(indicators.get("operating_margin"))}
부채비율: {format_indicator_percent(indicators.get("debt_ratio"))}
유동비율: {format_indicator_percent(indicators.get("current_ratio"))}

재무 위험요인
{list_text(financial_result.get("risk_factors", []), "자동 탐지된 위험요인 없음 — 위험이 없다는 의미는 아님")}

추가 확인사항
{list_text(financial_result.get("additional_checks", []), "자동 생성된 확인사항 없음 — 추가 확인이 불필요하다는 의미는 아님")}

3. 기업 사업 분석
{("분석 엔진: " + ("Groq " if company_result.get("analysis_mode") == "groq" else "OpenAI ") + str(company_result.get("ai_model") or "") if company_result.get("analysis_mode") in ("openai", "groq") else "")}
{("※ AI 장애 복구용 원문 발췌본으로 분석했습니다. 전체 공시를 별도 확인해야 합니다." if company_result.get("ai_reduced_source") else "")}
{("※ AI 기업분석 미완료 — 원문 키워드 기반 제한 분석이며 독립 검증이 필요합니다." if company_result.get("outage_limited") else "")}
{("※ AI 장애 복구용 핵심 원문 발췌본으로 분석했습니다. 전체 공시를 별도 확인해야 합니다." if company_result.get("gemini_reduced_source") else "")}
제품 및 서비스: {business.get("products_services", "분석 자료 없음")}
사업모델: {business.get("business_model", "분석 자료 없음")}
기술 경쟁력: {business.get("technology", "분석 자료 없음")}
시장 및 경쟁환경: {business.get("market", "분석 자료 없음")}
성장 가능성: {business.get("growth_prospects", "분석 자료 없음")}

사업 위험요인
{list_text(company_result.get("risk_factors", []), "자동 탐지된 사업 위험요인 없음 — 사업 위험이 없다는 의미는 아님")}

자료 검증사항 (아직 확인되지 않은 계획·계약·증빙)
{list_text(company_result.get("document_verifications", []))}

5개 평가항목별 강점·보완 근거
{assessment_details_text(company_result.get("assessment_details", {}))}
"""

# C 분석이 생성한 사전 실사 질문·자료 요청을 별도로 보존합니다.
report_text += "\n\n" + build_inspection_report_section(company_result, inspection_result)
report_text += f"""

5. 종합 검토 의견
{stale_opinion_note(has_opinion, cached_opinion)}
{opinion}

※ 본 문서는 검토 지원용 초안이며 최종 보증 여부나 신용등급을
자동으로 결정하지 않습니다. 담당자의 확인과 수정이 필요합니다.
"""

inspection_answers = inspection_result.get("answers", [])
inspection_answers = inspection_answers if isinstance(inspection_answers, list) else []
inspection_answers = [item for item in inspection_answers if isinstance(item, dict)]
reviewer_confirmed = sum(
    1 for item in inspection_answers if item.get("status") == "확인 완료"
)

st.subheader("③ 보고서 초안 확인")
st.caption("품질 검토·현장실사 반영 상태를 확인한 뒤 보고서 내용을 수정할 수 있습니다.")
quality_issues = quality_warnings(report_text, inspection_result)
if quality_issues:
    notice_card("보고서 품질 확인사항", quality_issues, kind="check")
else:
    secondary_note("보고서 초안의 기본 점검 항목이 충족되었습니다. 원문과 최종 판단은 담당자가 확인해야 합니다.")
if inspection_answers:
    st.success(
        f"현장실사 질문별 입력 기록 {len(inspection_answers)}건 반영 · "
        f"담당자 입력 기준 확인 완료 {reviewer_confirmed}건 · "
        f"미확인 및 기타 상태 {len(inspection_answers) - reviewer_confirmed}건"
    )
    if reviewer_confirmed == 0:
        st.info("현장실사 증빙 확인 완료로 인정된 항목은 없습니다. 사전 질문·답변은 미확인 상태로 표시됩니다.")
    else:
        st.caption("확인 완료는 담당자가 선택한 상태이며 제출 증빙을 시스템이 독립 검증했다는 뜻은 아닙니다.")
else:
    st.warning("저장된 현장실사 답변은 없지만, 기업분석에서 도출한 사전 확인 질문과 추가 요청자료는 보고서에 포함됩니다. 확인 상태는 미확인으로 표시합니다.")
if not financial_result:
    st.info("재무분석 결과가 없어 해당 항목은 ‘분석 자료 없음’으로 표시됩니다.")

report_hash = hashlib.sha256(report_text.encode("utf-8")).hexdigest()[:12]
with st.container(border=True):
    with st.container(key="mobile_report_editor"):
        edited_report = st.text_area(
            "보고서 내용 수정",
            value=report_text,
            height=600,
            key=f"report_editor_{company_id}_{report_hash}",
        )

# 파일 형식 선택 및 다운로드
with st.container(border=True):
    st.markdown("##### 📥 다운로드 파일 형식 선택")
    secondary_note("보고서 내용을 확인하고 원하는 형식을 선택하세요. 다운로드한 파일은 최종 검토가 필요합니다.")
    export_format = st.radio(
        "원하는 문서 형식을 선택하세요:",
        options=["PDF (.pdf)", "워드 (.docx)", "한글 (.hwpx)", "텍스트 (.txt)"],
        horizontal=True,
        label_visibility="collapsed",
        key=f"report_export_format_{company_id}",
    )
    
    safe_company_name = company_name.replace(" ", "_")
    
    download_data = None
    download_name = ""
    download_mime = ""
    try:
        if export_format == "PDF (.pdf)":
            download_data = generate_pdf_bytes(edited_report, company_name)
            download_name = f"{safe_company_name}_기업검토보고서.pdf"
            download_mime = "application/pdf"
        elif export_format == "워드 (.docx)":
            download_data = generate_docx_bytes(edited_report, company_name)
            download_name = f"{safe_company_name}_기업검토보고서.docx"
            download_mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        elif export_format == "한글 (.hwpx)":
            download_data = generate_hwpx_bytes(edited_report, company_name)
            download_name = f"{safe_company_name}_기업검토보고서.hwpx"
            download_mime = "application/hwp+zip"
        else:
            download_data = edited_report.encode("utf-8-sig")
            download_name = f"{safe_company_name}_기업검토보고서.txt"
            download_mime = "text/plain"
    except Exception as exc:
        # Export errors must not crash the report page or discard the edited draft.
        st.error(f"{export_format} 파일 생성에 실패했습니다. 관리자에게 오류 유형({type(exc).__name__})을 알려주세요.")
        st.info("현재 보고서 내용은 유지됩니다. 텍스트 또는 워드 형식으로 내려받을 수 있습니다.")
    
    if download_data is not None:
        st.download_button(
            label=f"보고서 초안 다운로드 ({export_format})",
            data=download_data,
            file_name=download_name,
            mime=download_mime,
            type="primary",
            use_container_width=True,
        )

# Show the optional survey after report output; never pass report text or user data.
st.divider()
st.subheader("📝 사용 후 만족도 조사")
st.write("서비스를 체험해 주셔서 감사합니다. 약 3분 동안 사용 경험과 개선 의견을 남겨주시면 도움이 됩니다.")
st.link_button("Google Forms 설문 참여하기 ↗", "https://docs.google.com/forms/d/e/1FAIpQLSdG0NE7hLhXaCvCUYt9lK03_gVVpl8g2ePHFdHeF7WpxAtgcA/viewform", use_container_width=True)
st.caption("선택 참여 · Google Forms가 새 화면에서 열립니다. 기업자료·분석 결과는 자동 전송하지 않습니다.")
