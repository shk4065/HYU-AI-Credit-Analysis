import streamlit as st
import fitz
import re
import csv
import io
import hashlib
import tempfile
from pathlib import Path
from difflib import SequenceMatcher

from supabase_client import get_supabase_client
from analysis_modules.employee_latest import choose_latest_employee
from step_navigation import render_next_step

st.title("① 기업자료 준비")
if st.session_state.get("access_mode") == "guest":
    # First visit: offer exactly two entry choices, with no forms rendered.
    # The choice is stored only in the browser session. Existing analyses and
    # company selections are NOT modified by choosing an entry method.
    guest_upload_method = st.session_state.get("guest_upload_method")
    if guest_upload_method not in ("dart", "pdf"):
        # Style only these two initial guest choices. The large click targets
        # work with both keyboard focus and touch; all other app buttons keep
        # their original dimensions and behavior.
        st.markdown(
            """
            <style>
            .st-key-guest_start_banner_cards [data-testid="stButton"] button {
                min-height: 176px;
                width: 100%;
                padding: 28px 24px;
                border-radius: 18px;
                font-size: 1.45rem;
                font-weight: 750;
                line-height: 1.5;
                white-space: normal;
                transition: transform 0.15s ease, box-shadow 0.15s ease;
                box-shadow: 0 4px 14px rgba(0, 0, 0, 0.07);
            }
            .st-key-guest_start_banner_cards [data-testid="stButton"] button p {
                font-size: inherit;
                font-weight: inherit;
                line-height: inherit;
                white-space: normal;
            }
            .st-key-guest_start_banner_cards [data-testid="stButton"] button:hover {
                transform: translateY(-2px);
                box-shadow: 0 9px 22px rgba(0, 0, 0, 0.12);
            }
            @media (max-width: 640px) {
                .st-key-guest_start_banner_cards [data-testid="stButton"] button {
                    min-height: 132px;
                    font-size: 1.22rem;
                    padding: 20px 16px;
                }
            }
            @media (prefers-reduced-motion: reduce) {
                .st-key-guest_start_banner_cards [data-testid="stButton"] button {
                    transition: none;
                }
                .st-key-guest_start_banner_cards [data-testid="stButton"] button:hover {
                    transform: none;
                }
            }
            </style>
            """,
            unsafe_allow_html=True,
        )
        with st.container(key="guest_start_banner_cards"):
            col_dart, col_pdf = st.columns(2, gap="large")
            with col_dart:
                if st.button(
                    "DART 공시로 시작 (PDF 불필요)",
                    key="guest_method_choose_dart",
                    use_container_width=True,
                    type="primary",
                ):
                    st.session_state["guest_upload_method"] = "dart"
                    st.rerun()
            with col_pdf:
                if st.button(
                    "파일 업로드로 시작 (PDF·워드·한글·텍스트)",
                    key="guest_method_choose_pdf",
                    use_container_width=True,
                ):
                    st.session_state["guest_upload_method"] = "pdf"
                    st.rerun()
        # Nothing else from this page is rendered before choosing a method.
        st.stop()

    if st.button("← 다른 방식 선택", key="guest_method_back"):
        st.session_state.pop("guest_upload_method", None)
        st.rerun()

    if guest_upload_method == "dart":
        import importlib
        import dart_entry_ui
        if getattr(dart_entry_ui, "GUEST_DART_UI_VERSION", None) != "2026-12-10-listed-alias-v2":
            dart_entry_ui = importlib.reload(dart_entry_ui)
        render_guest_dart_start = dart_entry_ui.render_guest_dart_start
        render_guest_dart_start()
        selected_guest = st.session_state.get("company_data") or {}
        selected_scope = st.session_state.get("company_id")
        if (str(selected_scope or "").startswith("guest-")
                and str(selected_guest.get("company_id") or "") == str(selected_scope)):
            picked_name = (selected_guest.get("company_info") or {}).get("company_name")
            if picked_name:
                st.success(f"선택한 기업: {picked_name}")
                render_next_step("app_pages/analysis.py", label="분석 결과", key="upload_dart")
        # DART mode never renders the PDF upload or manual company forms.
        st.stop()
    st.caption("PDF·워드·한글·텍스트 파일을 업로드하거나 기업정보를 직접 입력해 주세요.")
else:
    # Signed-in users may start with public DART filings without any PDF.
    # Choosing a path is UI-only: it does not create or overwrite DB records.
    signed_method = st.session_state.get("signed_upload_method")
    if signed_method not in ("dart", "pdf"):
        st.caption("공시 기업 검색 또는 PDF 업로드 중 시작할 방법을 선택해 주세요.")
        st.markdown(
            """
            <style>
            .st-key-signed_start_banner_cards [data-testid="stButton"] button {
                width: 100%; min-height: 148px; border-radius: 18px;
                padding: 22px 18px; font-size: 1.35rem; font-weight: 750;
                white-space: normal;
            }
            @media (max-width: 760px) {
                .st-key-signed_start_banner_cards [data-testid="stHorizontalBlock"] {
                    flex-direction: column !important; align-items: stretch !important;
                }
                .st-key-signed_start_banner_cards [data-testid="stHorizontalBlock"] > * {
                    width: 100% !important; max-width: 100% !important; min-width: 0 !important;
                }
                .st-key-signed_start_banner_cards [data-testid="stButton"] button {
                    min-height: 112px; font-size: 1.18rem;
                }
            }
            </style>
            """, unsafe_allow_html=True,
        )
        with st.container(key="signed_start_banner_cards"):
            dart_col, pdf_col = st.columns(2, gap="large")
            with dart_col:
                if st.button(
                    "DART 공시로 시작 (PDF 불필요)",
                    key="signed_method_choose_dart", type="primary",
                    use_container_width=True,
                ):
                    st.session_state["signed_upload_method"] = "dart"
                    st.rerun()
            with pdf_col:
                if st.button(
                    "파일 업로드로 시작 (PDF·워드·한글·텍스트)",
                    key="signed_method_choose_pdf",
                    use_container_width=True,
                ):
                    st.session_state["signed_upload_method"] = "pdf"
                    st.rerun()
        st.stop()

    if st.button("← 다른 방식 선택", key="signed_method_back"):
        st.session_state.pop("signed_upload_method", None)
        st.rerun()

    if signed_method == "dart":
        import importlib
        import signed_in_dart_start
        if getattr(signed_in_dart_start, "SIGNED_DART_UI_VERSION", None) != "2026-12-10-listed-alias-v1":
            signed_in_dart_start = importlib.reload(signed_in_dart_start)
        render_signed_in_dart_start = signed_in_dart_start.render_signed_in_dart_start
        render_signed_in_dart_start()
        # Never render PDF upload, manual company forms, or save action here.
        st.stop()

    st.caption("기업의 사업계획서, IR 자료 및 재무제표를 PDF·워드·한글·텍스트 형식으로 업로드하세요.")
if st.session_state.get("access_mode") == "signed_in":
    st.caption("이미 저장한 기업의 직원 수·업종 등만 고치려면 '저장된 기업 조회 → 기업 기본정보 수정'을 이용하세요. PDF 재업로드는 필요하지 않습니다.")


# 문서 종류 자동 분류
def classify_document(file_name):
    name = file_name.lower()

    if "사업계획" in name or "business" in name:
        return "business_plan"
    elif "ir" in name or "투자" in name:
        return "ir"
    elif "재무" in name or "financial" in name:
        return "financial_statement"
    else:
        return "unknown"


# PDF 텍스트 추출
uploaded_files = st.file_uploader(
    "기업 관련 파일을 업로드하세요 (PDF, 워드 DOCX, 한글 HWPX, 텍스트 TXT).",
    type=["pdf", "docx", "hwpx", "txt"],
    accept_multiple_files=True,
    key="company_pdf_uploads",
)

all_text = ""
documents = []

if uploaded_files:
    from analysis_modules.document_ingest import extract_document_text, DocumentReadError
    for uploaded_file in uploaded_files:
        try:
            if Path(uploaded_file.name).suffix.lower() == ".pdf":
                if not uploaded_file.getvalue() or len(uploaded_file.getvalue()) > 25 * 1024 * 1024:
                    raise DocumentReadError("PDF는 25MB 이하의 파일만 업로드할 수 있습니다.")
                pdf_document = fitz.open(
                    stream=uploaded_file.getvalue(),
                    filetype="pdf"
                )
    
                document_text = ""
                # Keep only a tiny list of statement-candidate pages for the
                # coordinate-aware parser; never retain raw PDF bytes in the DB.
                geometry_page_candidates = []
    
                for page_number, page in enumerate(pdf_document):
                    page_text = page.get_text("text", sort=True)
                    # Actual amounts may be printed in separate PDF columns and
                    # disappear from the row-based text representation.
                    if any(term in re.sub(r"\s+", "", page_text) for term in (
                        "재무상태표", "포괄손익계산서", "손익계산서"
                    )):
                        if len(geometry_page_candidates) < 200:
                            geometry_page_candidates.append((page_number + 1, page_text))
                    document_text += (
                        f"\n\n--- {uploaded_file.name} "
                        f"{page_number + 1}페이지 ---\n"
                    )
                    document_text += page_text
    
                # Only structured numeric candidates go to the current session.
                # Extraction issues never prevent basic PDF upload.
                geometry_rows = []
                try:
                    from analysis_modules.financial_geometry import extract_geometry_rows_from_document
                    geometry_rows = extract_geometry_rows_from_document(
                        pdf_document, geometry_page_candidates, uploaded_file.name
                    )
                except (ValueError, RuntimeError, TypeError):
                    pass
                finally:
                    pdf_document.close()
    
                all_text += document_text
    
                documents.append({
                    "file_name": uploaded_file.name,
                    "document_type": classify_document(uploaded_file.name),
                    "text": document_text,
                    "geometry_rows": geometry_rows,
                    "geometry_pages_checked": len(geometry_page_candidates),
                })
    
            else:
                document_text = extract_document_text(uploaded_file.getvalue(), uploaded_file.name)
                geometry_rows = []
                geometry_page_candidates = []
                all_text += document_text
                documents.append({
                    "file_name": uploaded_file.name,
                    "document_type": classify_document(uploaded_file.name),
                    "text": document_text,
                    "geometry_rows": geometry_rows,
                    "geometry_pages_checked": 0,
                })

        except Exception as e:
            st.error(f"{uploaded_file.name} 파일 읽기 오류: {e}")

    if all_text.strip():
        st.success("업로드한 문서 텍스트를 읽었습니다. 추출 내용을 확인해 주세요.")

        with st.expander("추출된 문서 내용 확인하기"):
            st.text_area(
                "문서 내용",
                value=all_text,
                height=250
            )


st.divider()

# B팀 PDF 추출 기능: 금액 후보를 확인용으로만 표시합니다.
# 연결/별도 기준, 기간, 단위가 확정되지 않은 값은 비율 계산에 사용하지 않습니다.
pdf_uploaded_files = [f for f in (uploaded_files or []) if Path(f.name).suffix.lower() == ".pdf"]
if pdf_uploaded_files:
    with st.expander("PDF 재무정보 자동 추출 (선택)"):
        st.caption("금액 후보는 원문 확인을 돕는 참고자료입니다. 같은 항목이 주석/표에 반복될 수 있으며, "
                   "연도별 숫자와 금액 단위를 자동 확정하지 않습니다.")
        fingerprint = hashlib.sha256()
        for file in pdf_uploaded_files:
            fingerprint.update(file.name.encode("utf-8"))
            fingerprint.update(file.getvalue())
        digest = fingerprint.hexdigest()
        preview = st.session_state.get("b_fin_candidate_preview", {})
        if st.button("PDF 재무 금액 후보 찾기"):
            candidates = []
            try:
                from analysis_modules.pdf_extractor import extract_financial_candidates
                with tempfile.TemporaryDirectory(prefix="credit_fin_") as folder:
                    for index, uploaded in enumerate(pdf_uploaded_files):
                        temp_file = Path(folder) / f"{index}.pdf"
                        temp_file.write_bytes(uploaded.getvalue())
                        found = extract_financial_candidates(str(temp_file))
                        for item in found:
                            candidates.append({
                                "문서": uploaded.name,
                                "PDF 페이지": item.get("page"),
                                "항목": item.get("label"),
                                "금액 후보": ", ".join(map(str, item.get("amounts", []))),
                                "원문": item.get("raw_line", ""),
                                "검증": "미검증",
                            })
                preview = {"fingerprint": digest, "rows": candidates}
                st.session_state["b_fin_candidate_preview"] = preview
                st.success(f"재무 수치 후보 {len(candidates)}건을 찾았습니다. 원본 PDF와 대조해 주세요.")
            except Exception as exc:
                st.error(f"재무 후보 추출 실패 ({type(exc).__name__}). 원본 문서를 확인해 주세요.")
        if preview.get("fingerprint") == digest:
            rows = preview.get("rows", [])
            if rows:
                st.dataframe(rows[:200], use_container_width=True, hide_index=True)
                if len(rows) > 200:
                    st.caption("최대 200건만 표시합니다. PDF에서 직접 나머지 항목을 확인해 주세요.")
            else:
                st.info("확인할 금액 후보가 없습니다. PDF에서 수치를 직접 확인해 입력해 주세요.")
        st.caption("확인한 수치는 기업정보 저장 후 '분석 결과' 화면에서 2개년 자료로 입력할 수 있습니다.")

# DART 사업보고서의 표지/회사개요에서 기본정보 후보 추출
def find_information(text, patterns):
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        if match:
            return match.group(1).strip()
    return ""


def _company_overview_slice(text):
    """목차를 제외하고 'I. 회사의 개요' 본문 구간만 정확히 추출합니다."""
    full = text or ""
    body_start = 0
    for m in re.finditer(r"(?m)^[ \t]*(?:I|Ⅰ)\.[ \t]*회사의[ \t]*개요[ \t]*$", full):
        body_start = m.start()
        break
    chunk = full[body_start:body_start + 35000]
    cutoff = len(chunk)
    for marker_pat in (
        r"(?m)^[ \t]*(?:II|Ⅱ)\.[ \t]*사업의[ \t]*내용",
        r"(?m)^[ \t]*(?:VII|Ⅶ)\.[ \t]*주주에[ \t]*관한[ \t]*사항",
        r"(?m)^[ \t]*1\.[ \t]*최대주주\s*현황",
    ):
        m = re.search(marker_pat, chunk)
        if m and 0 < m.start() < cutoff:
            cutoff = m.start()
    return chunk[:cutoff]


def extract_company_profile(text):
    # 공시문서의 띄어 쓴 표지 항목, 회사개요 서술형 문장을 모두 처리합니다.
    name = find_information(text, [
        r"회\s*사\s*명[ \t]*[:：][ \t]*([^\n]+)",
        r"기업명[ \t]*[:：][ \t]*([^\n]+)",
        r"회사명[ \t]*[:：][ \t]*([^\n]+)",
        r"당사의\s*명칭은\s*[\"“]?([^\"\n”]+)",
    ])
    name = name.strip(' "\u201c\u201d') if name else ""

    overview_head = _company_overview_slice(text)

    industry = find_information(overview_head, [
        r"업\s*종[ \t]*[:：][ \t]*([^\n]+)",
        r"사업분야[ \t]*[:：][ \t]*([^\n]+)",
        r"주요\s*사업의\s*내용[ \t]*[:：][ \t]*([^\n]+)",
        r"당사는[ \t]*([^\n]{5,100}?)\s*등을?\s*(?:주요\s*사업으로|주력으로)\s*영위",
    ])

    # '주요사업의 내용' 섹션에서 서술형 문장 앞부분 대신 핵심 사업분야만 정제 추출
    if not industry:
        main_biz = re.search(
            r"(?m)^[ \t]*[가-힣]\.[ \t]*주요\s*사업의\s*내용([\s\S]{0,1500}?)(?=\n[ \t]*[가-힣]\.[ \t]*|\Z)",
            overview_head,
        )
        biz_block = main_biz.group(1) if main_biz else ""
        # "당사의 주요 사업부문은 A, B 및 C로..." 패턴 처리
        m_dept = re.search(
            r"주요\s*사업부문은\s*([^\n.]{4,80}?)(?:으로|로|이며|이고)",
            biz_block,
        )
        if m_dept:
            items = m_dept.group(1).strip()
            if re.search(r"로봇", items):
                industry = f"산업용 로봇 제조업 ({items})"
            else:
                industry = f"{items} 개발 및 제조업"

    # 'II. 사업의 내용' 본문 또는 'I. 회사의 개요'에서 도메인 근거 기반 업종 보완
    if not industry:
        overview = re.search(
            r"(?:II|Ⅱ)\.\s*사업의\s*내용[\s\S]{0,3500}?1\.\s*사업의\s*개요([\s\S]{0,8000})",
            text,
        )
        scan_text = (overview.group(1) if overview else "") + "\n" + overview_head
        if (
            re.search(r"의료\s*인공지능|의료영상", scan_text)
            and re.search(r"소프트웨어|솔루션", scan_text)
        ):
            industry = "의료 인공지능 소프트웨어 개발 및 공급업"
        elif re.search(r"협동로봇|보행로봇|이족보행|초정밀지향마운트", scan_text):
            industry = "산업용 로봇 제조업 (협동로봇·보행로봇 등)"
        else:
            primary = re.search(
                r"([^\n.]{5,90}?)\s*(?:개발\s*및\s*서비스\s*공급|개발\s*및\s*공급|개발\s*및\s*제조)을?\s*주\s*업으로",
                text,
            )
            if primary:
                industry = re.sub(r"^(?:당사(?: 및 주요 종속회사)?는?\s*)?(?:사업 구조상\s*)?", "", primary.group(1).strip()).strip() + " 개발 및 공급업"

    industry = re.sub(r"^(?:당사(?: 및 주요 종속회사)?는?\s*)?(?:사업 구조상\s*)?", "", industry).strip()

    # 병원·약국 자동화 사업은 사업내용을 근거로 짧은 업종명으로 정리합니다.
    if industry and re.search(r"병원\s*/\s*약국|병원\s*및\s*약국|병원[·ㆍ]약국", industry):
        if re.search(r"자동화\s*시스템", industry) and re.search(r"소프트웨", industry):
            industry = "병원·약국 자동화 시스템 및 관련 소프트웨어 개발·제조업"
    # 서술형 문장 조각이 업종 필드에 들어가는 것을 방지합니다.
    if industry and re.search(r"전문기업|회사로서|기업으로서|당사는|의\s*주요\s*사업부문은", industry):
        industry = ""
    if industry and (len(industry) > 65 or industry.endswith(("소프트웨", "개발,", "생산하는", "은", "는", "이", "가"))):
        industry = ""

    # 최대주주(예: 삼성전자) 설립일이 오추출되지 않도록 I. 회사의 개요 본문만 탐색합니다.
    established = find_information(overview_head, [
        r"(?:당사는|회사는|주식회사\s*[가-힣A-Za-z0-9()㈜]+\s*(?:은|는))[\s\S]{0,40}?(\d{4}년\s*\d{1,2}월\s*\d{1,2}일)[\s\S]{0,40}?설립",
        r"(?:당사는|회사는)[\s\S]{0,40}?(\d{4}[.\-/]\d{1,2}[.\-/]\d{1,2})[\s\S]{0,40}?설립",
        r"(\d{4}년\s*\d{1,2}월\s*\d{1,2}일)[\s\S]{0,40}?법인전환",
        r"설립(?:일|연월일|일자)[ \t]*[:：][ \t]*(\d{4}[.\-/년 ]+\s*\d{1,2}[.\-/월 ]+\s*\d{1,2}\s*일?)",
        r"(\d{4}년\s*\d{1,2}월\s*\d{1,2}일)\s*설립",
    ])
    employee = find_information(text, [
        r"(?:직원|종업원)[ \t]*수[ \t]*[:：][ \t]*([\d,]+)[ \t]*명?",
    ])
    # DART 표는 '직 원 수', '합 계'처럼 글자 사이에 공백이 들어갈 수 있습니다.
    # 근속연수 헤더를 기준으로 실제 직원 표를 찾고, 총인원을 검증합니다.
    if not employee:
        for header in re.finditer(r"근\s*속\s*연\s*수", text):
            nearby = text[max(0, header.start() - 1200):header.start()]
            if not re.search(r"직\s*원\s*수|직\s*원\s*현\s*황", nearby):
                continue
            table = text[header.end():header.end() + 5000]
            for match in re.finditer(r"(?m)^[ \t]*합\s*계[ \t]+([^\n]+)", table):
                row = match.group(1)
                # 총인원은 평균 근속연수(소수) 바로 앞의 마지막 인원 열입니다.
                avg = re.search(r"(?<!\d)\d{1,2}\.\d+(?=\s|$)", row)
                if not avg:
                    continue
                counts = [int(x.replace(",", "")) for x in re.findall(r"\d[\d,]*", row[:avg.start()])]
                if len(counts) < 3:
                    continue
                regular, total = counts[0], counts[-1]
                # 다른 열의 숫자를 직원 수로 오인하지 않도록 검증합니다.
                if (1 <= regular <= total <= 1000000
                        and total - regular in counts[1:-1]):
                    employee = str(total)
                    break
            if employee:
                break
    registration = find_information(overview_head, [
        r"사업자\s*등록\s*번호[ \t]*[:：][ \t]*(\d{3}[- ]?\d{2}[- ]?\d{5})",
    ])
    return {
        "company_name": name,
        "business_type": industry,
        "established_date": established,
        "employee_count": employee.replace(",", ""),
        "business_registration_number": re.sub(r"\D", "", registration),
    }


st.subheader("② 기업 기본정보")

if st.button("업로드 문서에서 기업정보 자동 추출"):
    if not all_text.strip():
        st.warning("먼저 지원되는 문서 파일을 업로드해 주세요.")
    else:
        ordered = sorted(documents, key=lambda d: (0 if "사업보고서" in d["file_name"] else 1, d["file_name"]))
        profile = {key: "" for key in ("company_name", "business_type", "established_date", "employee_count", "business_registration_number")}
        profiles = [(doc, extract_company_profile(doc["text"])) for doc in ordered]
        # The first non-empty field is acceptable for stable fields such as
        # company name, but NOT for annual employee headcount.
        for doc, candidates in profiles:
            for key, value in candidates.items():
                if key != "employee_count" and value and not profile[key]:
                    profile[key] = value

        employee_choice = choose_latest_employee(profiles)
        if employee_choice["count"]:
            profile["employee_count"] = employee_choice["count"]
        for key, value in profile.items():
            if value:
                st.session_state[key] = value
        if employee_choice["status"] == "selected":
            st.caption(
                f"직원 수: {employee_choice['count']}명 · 기준일: "
                f"{employee_choice['reference_date']} · 출처: "
                f"{employee_choice['source_file']} (담당자 확인 필요)"
            )
        elif employee_choice["status"] == "selected_undated":
            st.warning(
                "직원 수의 기준일이 확인되지 않습니다. "
                "추출된 직원 수를 원문과 비교한 뒤 저장해 주세요."
            )
        elif employee_choice["status"] == "ambiguous":
            st.warning(
                "최신 직원 현황의 인원 수가 누락되었거나 문서 간 불일치합니다. "
                "이전 연도 직원 수로 자동 대체하지 않습니다. "
                "원본 사업보고서에서 확인 후 직접 입력해 주세요."
            )
            # An old auto-filled value from a previous upload must not be
            # silently kept when no safe headcount can be selected.
            st.session_state["employee_count"] = ""
        found = [key for key, value in profile.items() if value]
        if found:
            st.success(f"기업정보 {len(found)}개 항목의 후보를 추출했습니다. 원문과 대조해 주세요.")
        else:
            st.warning("기본정보를 찾지 못했습니다. '추출된 문서 내용 확인하기'에서 텍스트 추출 여부를 확인해 주세요.")
        st.caption("직원 수·사업자등록번호 등 문서에서 확인되지 않은 항목은 자동으로 채우지 않습니다.")
        with st.expander("자동 추출 진단 정보"):
            st.write("업로드된 문서 수:", len(documents))
            for doc in ordered:
                sample = doc["text"][:2500]
                st.write("파일:", doc["file_name"])
                st.write("추출 글자 수:", len(doc["text"]))
                st.write("기업명 후보:", extract_company_profile(doc["text"]).get("company_name") or "없음")
                st.write("업종 후보:", extract_company_profile(doc["text"]).get("business_type") or "없음")
                st.write("직원 수 후보:", extract_company_profile(doc["text"]).get("employee_count") or "없음")
                staff_headings = list(re.finditer(r"직원\s*현황", doc["text"]))
                st.write("직원 현황 제목 발견 수:", len(staff_headings))
                staff_terms = [
                    "직원", "종업원", "인력", "근로자", "근속연수",
                    "직 원", "직원수", "직원 수", "인원 현황",
                ]
                st.write("직원 관련 표현 검색 결과:", {
                    term: len(list(re.finditer(re.escape(term), doc["text"])))
                    for term in staff_terms
                })
                staff_candidates = []
                for term in ("근속연수", "종업원", "직원수", "직원 수", "인력 현황"):
                    for m in list(re.finditer(re.escape(term), doc["text"]))[:3]:
                        excerpt = doc["text"][max(0, m.start()-250):m.end()+850]
                        staff_candidates.append((term, excerpt))
                if staff_candidates:
                    st.caption("직원 수 관련 원문 발췌 (최대 15개)")
                    for term, excerpt in staff_candidates[:15]:
                        st.write("검색어:", term)
                        st.code(excerpt, language="text")

                if staff_headings:
                    staff_text = doc["text"][staff_headings[-1].end():staff_headings[-1].end() + 6000]
                    total_rows = re.findall(r"(?m)^[ \t]*합\s*계[ \t]+[^\n]+", staff_text)
                    st.write("직원 현황 근처 합계 행:", total_rows[:5] or "없음")

                staff = re.search(r"직원\s*현황", doc["text"])
                if staff:
                    st.code(doc["text"][staff.start():staff.start()+4500][-2000:], language="text")
                st.code(sample, language="text")
            st.caption("문서 미리보기에는 기업정보가 포함될 수 있으므로 외부에 공유하지 마세요.")

st.divider()

st.subheader("③ 추출 정보 확인 및 수정")
st.caption("자동 추출된 정보는 원본 문서와 대조한 후 수정해 주세요.")

company_name = st.text_input(
    "기업명",
    key="company_name"
)

business_type = st.text_input(
    "업종",
    key="business_type"
)

st.markdown("#### 한국표준산업분류(KSIC) 확인")
st.caption("위 업종은 사업내용에서 추출한 설명입니다. 공식 KSIC 코드와 동일하지 않습니다.")
@st.cache_data
def load_ksic_reference():
    """Load the official five-digit titles bundled with this project."""
    csv_path = Path(__file__).resolve().parents[1] / "data" / "ksic11_5digit.csv"
    if not csv_path.is_file():
        return []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        entries = [
            (row["코드"].strip(), row["분류명"].strip())
            for row in reader
            if re.fullmatch(r"\d{5}", row.get("코드", "").strip())
            and row.get("분류명", "").strip()
        ]
    return sorted(set(entries))


ksic_entries = load_ksic_reference()
if ksic_entries:
    st.success(f"제11차 한국표준산업분류 5자리 항목 {len(ksic_entries):,}개를 불러왔습니다.")
else:
    st.warning("내장 KSIC 분류표를 찾지 못했습니다. data/ksic11_5digit.csv를 확인해 주세요.")


def recommend_ksic(description, entries, limit=5):
    """공식 목록 내에서만 후보를 검색합니다. 분류 확정은 담당자가 수행합니다."""
    if not description or not entries:
        return []
    # 괄호와 조사(은/는/이/가/을/를/으로/로)를 제거해 핵심 어근 추출
    cleaned = re.sub(r"[()·,]", " ", description.lower())
    raw_words = re.findall(r"[가-힣a-z]{2,}", cleaned)
    words = set()
    for w in raw_words:
        stripped = re.sub(r"(?:으로|에서|까지|부터|은|는|이|가|을|를|의|와|과|로|등)$", "", w)
        if len(stripped) >= 2:
            words.add(stripped)
        if "로봇" in w:
            words.add("로봇")
    ignored = {"관련", "사업", "기업", "전문", "주요", "제품", "서비스", "개발", "공급", "제조업", "하는"}
    words -= ignored
    ranked = []
    for code, name in entries:
        target = name.lower()
        overlaps = sum(min(len(word), 5) for word in words if word in target)
        similarity = SequenceMatcher(None, description[:100].lower(), target).ratio()
        score = overlaps * 2 + similarity
        if overlaps or similarity > 0.35:
            ranked.append((score, code, name))
    ranked.sort(key=lambda item: (-item[0], item[1]))
    return [(code, name) for _, code, name in ranked[:limit]]


if ksic_entries:
    recommendations = recommend_ksic(business_type, ksic_entries)
    if recommendations:
        st.write("사업내용 기반 KSIC 참고 후보 (자동 확정 아님)")
        for code, name in recommendations:
            st.write(f"• {code} — {name}")
    selected_code = st.session_state.get("industry_code", "")
    selected_name = st.session_state.get("industry_name", "")
    selected_value = f"{selected_code} | {selected_name}" if selected_code and selected_name else ""
    query = st.text_input("KSIC 코드 또는 분류명 검색", key="ksic_search")
    matched = [(code, name) for code, name in ksic_entries
               if query.lower().strip() in f"{code} {name}".lower()]
    visible = matched[:200]
    options = ["선택하지 않음"] + [f"{code} | {name}" for code, name in visible]
    if selected_value and selected_value not in options:
        options.insert(1, selected_value)
    if not query.strip() and len(matched) > 200:
        st.caption("전체 목록 중 처음 200개만 표시됩니다. 코드 또는 업종명을 검색해 주세요.")
    if recommendations:
        for code, name in recommendations:
            option = f"{code} | {name}"
            if option not in options:
                options.append(option)
    chosen = st.selectbox(
        "담당자 확인 후 산업분류 선택",
        options,
        index=options.index(selected_value) if selected_value in options else 0,
        key="ksic_verified_selection",
    )
    if chosen != "선택하지 않음":
        code, name = chosen.split(" | ", 1)
        st.session_state["industry_code"] = code
        st.session_state["industry_name"] = name
        st.caption(f"선택된 코드: {code} / 분류명: {name} (담당자 확인 필요)")
    else:
        st.session_state.pop("industry_code", None)
        st.session_state.pop("industry_name", None)

else:
    st.info("공식 분류표가 등록되지 않아 KSIC 코드를 자동 확정하지 않습니다. 기존 업종 설명은 계속 저장할 수 있습니다.")
st.caption("공식 코드가 확인되지 않으면 임의의 코드를 생성하지 않습니다.")

established_date = st.text_input(
    "설립일",
    key="established_date"
)

employee_count = st.text_input(
    "직원 수",
    key="employee_count"
)

business_registration_number = st.text_input(
    "사업자등록번호 (선택, 숫자 10자리)",
    key="business_registration_number",
    placeholder="예: 0000000000"
)


# 기업정보 및 자료 저장
is_guest = st.session_state.get("access_mode") == "guest"
if is_guest:
    st.caption("체험 모드에서는 파일과 기업정보를 브라우저 세션에만 보관합니다.")

if st.button("체험 분석 준비 (저장 안 함)" if is_guest else "기업정보 및 자료 저장"):
    if is_guest:
        if not company_name.strip():
            st.warning("기업명을 입력해 주세요.")
            st.stop()
        # Do not even construct a Supabase client for guests.
        from uuid import uuid4
        company_id = "guest-" + str(uuid4())
        registration_number = re.sub(r"[^0-9]", "", business_registration_number)
        if registration_number and len(registration_number) != 10:
            st.error("사업자등록번호는 숫자 10자리로 입력해 주세요.")
            st.stop()
        for key in ("financial_analysis_result", "company_analysis_result", "inspection_results"):
            st.session_state.pop(key, None)
        st.session_state["company_id"] = company_id
        st.session_state["company_data"] = {
            "company_id": company_id,
            "company_info": {
                "company_name": company_name.strip(),
                "business_registration_number": registration_number or None,
                "industry": business_type.strip(),
                "industry_code": st.session_state.get("industry_code"),
                "industry_name": st.session_state.get("industry_name"),
                "establishment_date": established_date.strip(),
                "employee_count": employee_count,
            },
            "documents": documents,
            "financial_analysis": None,
        }
        st.session_state["financial_data"] = {
            "company_id": company_id,
            "company_name": company_name.strip(),
            "currency": "KRW", "unit": "원", "financials": [],
        }
        st.success("체험용 자료가 준비되었습니다. 다음 단계로 진행해 주세요.")
        render_next_step("app_pages/analysis.py", label="분석 결과", key="upload_pdf")
        st.caption("체험 자료는 현재 세션에만 유지됩니다. Supabase에는 저장하지 않았습니다.")
        st.stop()

    if not company_name.strip():
        st.warning("기업명을 입력해 주세요.")

    else:
        try:
            # 1. Supabase 연결
            supabase = get_supabase_client()

            # 2. 사업자등록번호 형식 확인
            registration_number = re.sub(
                r"[^0-9]", "", business_registration_number
            )

            if registration_number and len(registration_number) != 10:
                st.error("사업자등록번호는 숫자 10자리로 입력해 주세요.")
                st.stop()

            # 3. 기업 기본정보 payload 구성
            # Supabase RLS also verifies this owner on insert/update.
            authenticated = supabase.auth.get_user().user
            if authenticated is None:
                raise PermissionError("로그인이 필요합니다.")
            company_payload = {
                "user_id": str(authenticated.id),
                "company_name": company_name.strip(),
                "business_registration_number": registration_number or None,
                "industry": business_type.strip() or None,
                "industry_code": st.session_state.get("industry_code") or None,
                "industry_name": st.session_state.get("industry_name") or None,
                "establishment_date": established_date.strip() or None,
                "employee_count": (
                    int(employee_count)
                    if employee_count.strip().isdigit()
                    else None
                )
            }

            # 4. 기존 기업 조회
            # 등록번호가 있으면 등록번호로, 없으면 기업명으로 중복 여부를 확인합니다.
            if registration_number:
                existing_response = (
                    supabase.table("companies")
                    .select("id")
                    .eq("business_registration_number", registration_number)
                    .limit(2)
                    .execute()
                )
            else:
                existing_response = (
                    supabase.table("companies")
                    .select("id")
                    .eq("company_name", company_name.strip())
                    .limit(2)
                    .execute()
                )

            existing_companies = existing_response.data or []

            if len(existing_companies) > 1:
                st.error(
                    "동일한 기업 식별정보를 가진 기업이 여러 건 있습니다. "
                    "기존 중복 데이터를 먼저 확인·정리한 후 다시 저장해 주세요."
                )
                st.stop()

            if len(existing_companies) == 1:
                # 기존 기업이면 같은 ID를 유지하고 기본정보만 갱신합니다.
                company_id = existing_companies[0]["id"]
                (
                    supabase.table("companies")
                    .update(company_payload)
                    .eq("id", company_id)
                    .execute()
                )
                company_save_message = "기존 기업정보를 갱신했습니다."
            else:
                # 조회 결과가 없을 때만 신규 기업을 생성합니다.
                company_response = (
                    supabase.table("companies")
                    .insert(company_payload)
                    .select("id")
                    .execute()
                )
                company_id = company_response.data[0]["id"]
                company_save_message = "신규 기업정보를 등록했습니다."

            # 5. 업로드 문서 저장
            # 같은 기업에 같은 파일명이 이미 있으면 새 행을 만들지 않고 내용을 갱신합니다.
            saved_documents = []

            for document in documents:
                existing_document = (
                    supabase.table("documents")
                    .select("id")
                    .eq("company_id", company_id)
                    .eq("file_name", document["file_name"])
                    .limit(1)
                    .execute()
                )

                document_payload = {
                    "company_id": company_id,
                    "file_name": document["file_name"],
                    "document_type": document["document_type"],
                    "extracted_text": document["text"]
                }

                if existing_document.data:
                    (
                        supabase.table("documents")
                        .update(document_payload)
                        .eq("id", existing_document.data[0]["id"])
                        .execute()
                    )
                else:
                    (
                        supabase.table("documents")
                        .insert(document_payload)
                        .execute()
                    )

                saved_documents.append(document["file_name"])

            # 6. 다음 페이지에서 사용할 데이터 저장
            company_data = {
                "company_id": company_id,
                "company_info": {
                    "company_name": company_name,
                    "business_registration_number": registration_number or None,
                    "industry": business_type,
                    "industry_code": st.session_state.get("industry_code"),
                    "industry_name": st.session_state.get("industry_name"),
                    "establishment_date": established_date,
                    "employee_count": employee_count
                },
                "documents": documents,
                "financial_analysis": None
            }

            financial_data = {
                "company_id": company_id,
                "company_name": company_name,
                "currency": "KRW",
                "unit": "원",
                "financials": []
            }

            # Prevent analysis/inspection results from a previously selected company leaking into this one.
            previous_id = st.session_state.get("company_id")
            if previous_id != company_id:
                for key in ("financial_analysis_result", "company_analysis_result", "inspection_results"):
                    st.session_state.pop(key, None)
            st.session_state["company_data"] = company_data
            st.session_state["financial_data"] = financial_data
            st.session_state["company_id"] = company_id

            st.success(company_save_message)
            st.session_state["upload_next_ready_scope"] = str(company_id)
            st.caption(f"저장·갱신된 문서: {len(saved_documents)}개")

            if not registration_number:
                st.info(
                    "사업자등록번호가 없어 기업명으로 기존 기업을 조회했습니다. "
                    "기업명이 같은 별도 법인이 있을 수 있으므로 실제 기업 자료에서는 "
                    "사업자등록번호 입력을 권장합니다."
                )

            # Team-internal payload inspection is not shown to end users.
            # Data remains available in session_state for downstream analysis.

        except Exception as e:
            st.error("Supabase 저장 중 오류가 발생했습니다.")
            st.exception(e)

# Keep the next-step control available after Streamlit reruns. Only a
# confirmed guest PDF preparation or successful signed-in save can unlock it.
selected_company = st.session_state.get("company_data") or {}
selected_id = st.session_state.get("company_id")
if (is_guest and st.session_state.get("guest_upload_method") == "pdf"
        and str(selected_id or "").startswith("guest-")
        and str(selected_company.get("company_id") or "") == str(selected_id)
        and (selected_company.get("company_info") or {}).get("company_name") == company_name.strip()):
    render_next_step("app_pages/analysis.py", label="분석 결과", key="upload_pdf")
elif (not is_guest and selected_id
      and str(st.session_state.get("upload_next_ready_scope") or "") == str(selected_id)
      and str(selected_company.get("company_id") or "") == str(selected_id)):
    render_next_step("app_pages/analysis.py", label="분석 결과", key="upload_signed_in")
