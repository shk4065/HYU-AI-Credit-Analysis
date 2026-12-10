"""Browse previously saved companies without exposing internal UUIDs."""
import streamlit as st
import hashlib
import fitz

from company_selector import load_company
from analysis_modules.dart_company_profile import display_industry_fields
from analysis_modules.company_pdf_profile import (
    extract_pdf_profile_suggestions, safe_apply_pdf_suggestions,
)
from supabase_client import get_supabase_client
from analysis_modules.company_profile_edit import (
    PROFILE_FIELDS, prepare_company_profile_patch, has_edit_conflict,
)

st.title("② 저장된 기업 조회")
st.caption("Supabase에 저장된 기업을 검색하고 기존 자료를 불러옵니다.")

try:
    response = (get_supabase_client().table("companies")
                .select("id,company_name,business_registration_number,industry,industry_code,industry_name,establishment_date,employee_count")
                .order("company_name").execute())
    companies = response.data or []
except Exception as exc:
    st.error(f"기업 목록을 조회하지 못했습니다: {type(exc).__name__}")
    st.stop()

query = st.text_input("기업명 검색", placeholder="조회할 기업명을 입력하세요").strip().casefold()
matched = [company for company in companies
           if query in (company.get("company_name") or "").casefold()]
st.caption(f"조회 가능한 기업 {len(companies):,}개 · 검색 결과 {len(matched):,}개")

if not matched:
    st.info("일치하는 기업이 없습니다.")
    st.stop()

by_id = {company["id"]: company for company in matched}
selected_id = st.session_state.get("company_id")
options = list(by_id)
choice = st.selectbox(
    "조회할 기업 선택",
    options,
    index=options.index(selected_id) if selected_id in by_id else 0,
    format_func=lambda company_id: by_id[company_id].get("company_name") or "이름 없음",
)
selected = by_id[choice]
duplicate_count = sum(
    (item.get("company_name") or "") == (selected.get("company_name") or "")
    for item in matched
)
if duplicate_count > 1:
    st.warning("같은 이름의 기업이 여러 건 있습니다. 아래 사업자등록번호와 기본정보를 확인해 주세요.")

st.subheader("기업 기본정보")
display_info = display_industry_fields(selected)
left, right = st.columns(2)
with left:
    st.write("**기업명**", selected.get("company_name") or "미입력")
    st.write("**업종**", display_info.get("industry") or "미입력")
    st.write("**KSIC 산업분류**", (
        f'{display_info.get("industry_code")} · {display_info.get("industry_name") or ""}'
        if display_info.get("industry_code") else "미선택"
    ))
with right:
    st.write("**사업자등록번호**", selected.get("business_registration_number") or "미입력")
    st.write("**설립일**", selected.get("establishment_date") or "미입력")
    count = selected.get("employee_count")
    st.write("**직원 수**", str(count) if count is not None else "미입력")

# Editing saved corporate basics must never require the original PDF
# or write documents/financial_analyses/company_analyses/inspection_results.
with st.expander("기업 기본정보 수정 (PDF 재업로드 불필요)", expanded=False):
    st.caption(
        "기존 저장 기록에서 필요한 항목만 바꿀 수 있습니다. "
        "변경하지 않은 정보와 기존 PDF·재무분석·기업분석·실사 기록은 그대로 유지합니다."
        " 기존 기업분석 결과와 AI 검토의견은 자동으로 다시 생성하지 않습니다."
    )
    base = {key: selected.get(key) for key in PROFILE_FIELDS}
    epoch = st.session_state.get("profile_edit_epoch", 0)

    # This optional PDF is used ONLY for provisional form suggestions.
    # Never INSERT/UPDATE it in the stored documents table.
    st.caption(
        "새 사업보고서 PDF **한 개만** 선택하면 직원 현황의 기준일과 인원 수를 "
        "자동 추출해 아래 수정칸에 입력합니다. 업로드만으로 DB는 바뀌지 않습니다."
    )
    pdf_file = st.file_uploader(
        "새 PDF 하나로 기업정보 자동 채우기 (선택)",
        type=["pdf"],
        accept_multiple_files=False,
        key=f"profile_edit_{choice}_single_pdf",
    )
    pdf_marker = f"profile_edit_{choice}_last_pdf_hash"
    pdf_preview = f"profile_edit_{choice}_pdf_preview"
    if pdf_file is None:
        st.session_state.pop(pdf_marker, None)
        st.session_state.pop(pdf_preview, None)
    else:
        try:
            pdf_bytes = pdf_file.getvalue()
            if len(pdf_bytes) > 40 * 1024 * 1024:
                raise ValueError("PDF 크기가 40MB를 초과합니다. 더 작은 사업보고서를 사용해 주세요.")
            # Version the temporary result cache: the same PDF may have
            # failed with an older parser before a hot-reload/deployment.
            digest = hashlib.sha256(b"staff-table-layout-v2|" + pdf_bytes).hexdigest()
            if st.session_state.get(pdf_marker) != digest:
                with fitz.open(stream=pdf_bytes, filetype="pdf") as pdf:
                    if pdf.needs_pass:
                        raise ValueError("암호화된 PDF는 분석할 수 없습니다.")
                    if len(pdf) > 1200:
                        raise ValueError("PDF 페이지가 너무 많습니다. 1,200페이지 이하 자료를 사용해 주세요.")
                    pdf_text = "\n".join(page.get_text("text") for page in pdf)
                candidate = extract_pdf_profile_suggestions(
                    pdf_text, pdf_file.name, selected.get("company_name") or ""
                )
                proposed = safe_apply_pdf_suggestions(base, candidate)
                for field, value in proposed.items():
                    widget_key = f"profile_edit_{choice}_{epoch}_{field}"
                    st.session_state[widget_key] = value
                st.session_state[pdf_preview] = {
                    "status": candidate["status"],
                    "staff_reference_date": candidate["staff_reference_date"],
                    "employee_count": candidate["fields"].get("employee_count"),
                    "updated_fields": tuple(proposed),
                    "source_file": pdf_file.name,
                    "note": candidate.get("note") or "",
                }
                st.session_state[pdf_marker] = digest

            summary = st.session_state.get(pdf_preview) or {}
            if summary.get("status") == "wrong_company":
                st.error(
                    "선택한 기업과 PDF의 회사명이 일치하지 않습니다. "
                    "다른 기업의 정보가 섞이지 않도록 자동 입력하지 않았습니다."
                )
            elif summary.get("updated_fields"):
                st.success("PDF에서 확인한 후보를 수정칸에 자동 입력했습니다. 원문과 대조 후 저장해 주세요.")
                if summary.get("employee_count"):
                    st.caption(
                        f"직원 수 후보: {summary['employee_count']}명 · "
                        f"직원 현황 기준일: {summary.get('staff_reference_date') or '확인 불가'} · "
                        f"PDF: {summary.get('source_file')}"
                    )
            else:
                st.info(
                    "이 PDF에서는 새로 입력할 수 있는 확실한 기본정보를 찾지 못했습니다. "
                    "기존 값은 유지하며, 필요한 항목을 직접 입력할 수 있습니다."
                )
            if summary.get("note"):
                st.caption(summary["note"])
        except (ValueError, RuntimeError, fitz.FileDataError) as exc:
            st.warning(f"PDF 자동 입력을 완료하지 못했습니다: {exc}")
        except Exception as exc:
            st.error(
                "PDF 처리 중 오류가 발생했습니다. PDF 내용을 저장하지 않았습니다."
            )
            st.caption(f"오류 유형: {type(exc).__name__}")

    # Initialize form values before creating any Streamlit widgets.
    # New uploads change only candidate fields; manual edits in other
    # fields survive reruns.
    for field in PROFILE_FIELDS:
        widget_key = f"profile_edit_{choice}_{epoch}_{field}"
        if widget_key not in st.session_state:
            st.session_state[widget_key] = str(base.get(field) or "")

    with st.form(f"company_profile_edit_{choice}"):
        edited = {}
        labels = {
            "company_name": "기업명",
            "industry": "업종",
            "establishment_date": "설립일",
            "employee_count": "직원 수 (PDF 후보 자동 입력 후 직접 수정 가능)",
            "business_registration_number": "사업자등록번호 (선택)",
            "industry_code": "KSIC 산업분류 코드 (선택)",
            "industry_name": "KSIC 산업분류명 (선택)",
        }
        for field in PROFILE_FIELDS:
            edited[field] = st.text_input(
                labels[field],
                key=f"profile_edit_{choice}_{epoch}_{field}",
            )
        submitted = st.form_submit_button(
            "변경한 항목만 저장", type="primary", use_container_width=True
        )
    if submitted:
        try:
            patch = prepare_company_profile_patch(base, edited)
            if not patch:
                st.info("변경된 항목이 없어 저장하지 않았습니다.")
            else:
                db = get_supabase_client()
                response = db.auth.get_user()
                user = getattr(response, "user", None)
                user_id = str(getattr(user, "id", "") or "")
                if not user_id or user_id != st.session_state.get("auth_user_id"):
                    raise PermissionError("로그인 계정을 확인할 수 없습니다.")

                # Re-read only the current user's selected company. Protect
                # against overwriting changed columns edited in another tab.
                latest_response = (
                    db.table("companies")
                    .select("id," + ",".join(PROFILE_FIELDS))
                    .eq("id", choice)
                    .eq("user_id", user_id)
                    .limit(1)
                    .execute()
                )
                if len(latest_response.data or []) != 1:
                    raise PermissionError("수정할 기업을 현재 계정에서 찾지 못했습니다.")
                if has_edit_conflict(base, latest_response.data[0], patch):
                    st.error(
                        "다른 화면에서 해당 항목이 먼저 수정됐습니다. "
                        "페이지를 새로고침하고 최신 값을 확인해 주세요."
                    )
                else:
                    saved = (
                        db.table("companies")
                        .update(patch)
                        .eq("id", choice)
                        .eq("user_id", user_id)
                        .select("id," + ",".join(PROFILE_FIELDS))
                        .execute()
                    )
                    if len(saved.data or []) != 1:
                        raise PermissionError("변경사항이 저장되지 않았습니다.")
                    current_record = saved.data[0]
                    if st.session_state.get("company_id") == choice:
                        company_session = st.session_state.get("company_data") or {}
                        info = company_session.get("company_info") or {}
                        info.update({
                            "company_name": current_record.get("company_name") or "",
                            "industry": current_record.get("industry") or "",
                            "establishment_date": current_record.get("establishment_date") or "",
                            "employee_count": current_record.get("employee_count"),
                            "business_registration_number": current_record.get("business_registration_number"),
                            "industry_code": current_record.get("industry_code"),
                            "industry_name": current_record.get("industry_name"),
                        })
                        # App pages use this nested field name for consistency.
                        info["establishment_date"] = current_record.get("establishment_date") or ""
                        company_session["company_info"] = info
                        st.session_state["company_data"] = company_session
                        financial_data = st.session_state.get("financial_data")
                        if isinstance(financial_data, dict):
                            financial_data["company_name"] = current_record.get("company_name") or ""
                    st.session_state["profile_edit_epoch"] = epoch + 1
                    st.session_state["profile_edit_notice"] = (
                        "기업 기본정보의 변경 항목만 저장했습니다. "
                        "PDF 및 B·C 분석 결과는 변경하지 않았습니다."
                    )
                    st.rerun()
        except ValueError as exc:
            st.warning(str(exc))
        except Exception as exc:
            st.error(
                "기업 기본정보 저장에 실패했습니다. "
                "로그인 상태와 수정 권한을 확인해 주세요."
            )
            st.caption(f"오류 유형: {type(exc).__name__}")

notice = st.session_state.pop("profile_edit_notice", None)
if notice:
    st.success(notice)

try:
    documents_response = (get_supabase_client().table("documents")
                          .select("file_name,document_type")
                          .eq("company_id", choice).execute())
    saved_documents = documents_response.data or []
except Exception as exc:
    saved_documents = []
    st.warning(f"문서 목록을 조회하지 못했습니다: {type(exc).__name__}")

st.subheader(f"저장된 문서 ({len(saved_documents)}개)")
if saved_documents:
    for doc in saved_documents:
        st.write(f'• {doc.get("file_name") or "이름 없음"} ({doc.get("document_type") or "미분류"})')
else:
    st.info("등록된 문서가 없습니다.")

if st.button("이 기업으로 작업하기", type="primary"):
    try:
        load_company(choice)
        st.rerun()
    except Exception as exc:
        st.error(f"기업자료를 불러오지 못했습니다: {type(exc).__name__}")

if st.session_state.get("company_id") == choice:
    st.info("현재 선택된 작업 기업입니다. 왼쪽 메뉴에서 기업분석, 현장실사 또는 보고서로 이동할 수 있습니다.")
