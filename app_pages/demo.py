"""No-login demonstration: no database client, no persisted company records."""
import hashlib
import os

import fitz
import streamlit as st

from analysis_modules.company_analysis import run_company_analysis

st.subheader("비로그인 AI 기업분석 체험")
st.caption("이 화면은 Supabase를 읽거나 쓰지 않습니다. 결과는 현재 Streamlit 세션에만 남습니다.")
st.warning("공개 또는 가상 기업자료만 사용해 주세요. AI 분석을 실행하면 입력 텍스트가 Google Gemini API로 전송됩니다.")

SAMPLE = """가상기업 체험용 예시 자료
회사명: 주식회사 데모테크 (가상기업)
사업의 내용
주요 제품: 매장 재고를 자동으로 집계하는 소프트웨어를 개발하고 월 사용료를 받습니다.
주요 서비스: 재고 알림 대시보드와 정기 운영 지원 서비스를 제공합니다.
사업모델: 기업 고객에게 월 구독료로 소프트웨어를 공급합니다.
연구개발: 재고 데이터 정합성 검사 알고리즘을 연구합니다.
시장 및 경쟁: 경쟁사 비교·시장 규모에 대한 검증 자료는 제공되지 않았습니다.
성장 가능성: 향후 다른 업종으로 확대할 계획이며 실적 근거는 아직 없습니다.
"""
source = st.radio("체험 자료", ["가상기업 예시", "PDF 업로드"], horizontal=True)
if source == "PDF 업로드":
    uploaded = st.file_uploader("공개·가상 PDF 1개 (최대 5MB, 앞부분 최대 15페이지)", type="pdf")
    text = ""
    if uploaded:
        raw = uploaded.getvalue()
        if len(raw) > 5 * 1024 * 1024:
            st.error("5MB 이하의 PDF만 체험할 수 있습니다.")
        else:
            try:
                with fitz.open(stream=raw, filetype="pdf") as pdf:
                    text = "\n".join(page.get_text("text", sort=True) for page in list(pdf)[:15])[:50000]
                if not text.strip():
                    st.warning("PDF에서 텍스트를 추출하지 못했습니다. 이미지 전용 PDF일 수 있습니다.")
            except Exception:
                st.error("PDF를 열 수 없습니다. 파일 형식을 확인해 주세요.")
else:
    text = SAMPLE

signature = hashlib.sha256(text.encode("utf-8")).hexdigest()
if st.session_state.get("guest_source_signature") != signature:
    st.session_state.pop("guest_analysis_result", None)
    st.session_state["guest_source_signature"] = signature

if st.button("저장 없이 AI 기업분석 체험", type="primary", disabled=not text.strip()):
    if "guest_analysis_result" in st.session_state:
        st.info("현재 세션의 결과를 재사용합니다.")
    else:
        os.environ["GEMINI_API_KEY"] = str(st.secrets.get("GEMINI_API_KEY", ""))
        os.environ["GEMINI_MODEL"] = str(st.secrets.get("GEMINI_MODEL", "gemini-3.5-flash-lite"))
        try:
            with st.spinner("기업자료를 분석하고 있습니다..."):
                result = run_company_analysis(text)
            if result.get("status") == "success" and result.get("analysis_mode") == "gemini":
                st.session_state["guest_analysis_result"] = result
                st.success("AI 기업분석이 완료되었습니다. 데이터베이스에는 저장되지 않았습니다.")
            else:
                st.error("AI 분석을 완료하지 못했습니다. 모델 사용 한도와 서버 설정을 확인해 주세요.")
        except Exception:
            st.error("체험 분석이 실패했습니다. 잠시 후 다시 시도해 주세요.")

result = st.session_state.get("guest_analysis_result")
if result:
    st.subheader("AI 기업분석 결과")
    labels = {
        "products_services": "제품 및 서비스", "business_model": "사업모델",
        "technology": "기술 경쟁력", "market": "시장 및 경쟁환경",
        "growth_prospects": "성장 가능성",
    }
    business = result.get("business_analysis") or {}
    report = ["AI 기업진단 체험 결과 (비로그인·미저장)", ""]
    for field, name in labels.items():
        value = str(business.get(field) or "자료에서 확인되지 않음")
        st.markdown(f"**{name}**")
        st.write(value)
        report.extend([name, value, ""])
    st.markdown("**현장실사 확인 질문**")
    for item in result.get("field_inspection_questions") or []:
        question = item.get("question", "") if isinstance(item, dict) else str(item)
        if question:
            st.write("- " + question)
            report.append("- " + question)
    st.download_button("결과를 내 컴퓨터에 다운로드", data="\n".join(report),
                       file_name="AI_기업진단_체험결과.txt", mime="text/plain")
    if st.button("체험 결과 지우기"):
        st.session_state.pop("guest_analysis_result", None)
        st.rerun()
st.caption("로그인하지 않은 체험 결과는 Supabase에 저장되지 않습니다. 세션 종료 시 복원할 수 없습니다.")
