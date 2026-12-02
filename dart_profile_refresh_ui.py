"""Explicit Open DART basic-profile refresh for signed-in saved companies.

DART preview updates the current session only. Database writes require a
separate click and fill only fields that are still blank in the latest row.
"""
from datetime import date

import streamlit as st

from dart_entry_ui import _directory
from analysis_modules.dart_api import DartError, search_corporations
from analysis_modules.dart_company_profile import (
    normalized_corp_name, fetch_company_basics, merge_missing_company_fields,
)

PROFILE_FIELDS = ("industry", "industry_code", "industry_name", "establishment_date")


def _nonempty(value):
    return value is not None and str(value).strip().lower() not in ("", "none", "null")


def _candidate_matches(directory, company_name):
    expected = normalized_corp_name(company_name)
    return [
        row for row in search_corporations(directory, company_name)
        if normalized_corp_name(row.get("corp_name")) == expected
        and str(row.get("corp_code") or "").isdigit()
        and len(str(row["corp_code"])) == 8
    ]


def render_signed_in_dart_basics_refresh(company_id, company_data, company_info, db):
    """Show read-only DART retrieval, then opt-in persistence of missing fields."""
    if not company_id or not company_info.get("company_name"):
        return

    scope = str(company_id)
    name = str(company_info["company_name"])
    preview_key = f"signed_in_dart_overview_preview_{scope}"
    candidate_key = f"signed_in_dart_overview_candidates_{scope}"
    choice_key = f"signed_in_dart_overview_choice_{scope}"
    current_preview = st.session_state.get(preview_key) or {}
    if current_preview.get("company_name") != name:
        st.session_state.pop(preview_key, None)
        current_preview = {}

    missing = [field for field in ("industry", "establishment_date") if not _nonempty(company_info.get(field))]
    if missing:
        st.caption("저장된 업종 또는 설립일이 비어 있습니다. DART 기업개황에서 해당 기업의 기본정보를 다시 조회할 수 있습니다.")
    else:
        st.caption("저장된 기업정보가 있어도 최신 DART 기업개황을 다시 조회할 수 있습니다. 기존 입력값은 자동 변경하지 않습니다.")

    if st.button("DART 기업 기본정보 다시 조회", key=f"signed_in_dart_lookup_{scope}",
                 use_container_width=True):
        st.session_state.pop(preview_key, None)
        try:
            api_key = str(st.secrets.get("DART_API_KEY", "") or "").strip()
            if not api_key:
                st.error("DART 인증키가 설정되지 않아 기업 기본정보를 조회할 수 없습니다.")
            else:
                matches = _candidate_matches(_directory(api_key), name)
                st.session_state[candidate_key] = matches
                if not matches:
                    st.warning("저장된 기업명과 정확히 일치하는 DART 법인을 찾지 못했습니다. 기업명을 확인해 주세요.")
                else:
                    st.success("DART에서 같은 이름의 법인을 찾았습니다. 아래 법인을 확인하고 공시정보를 가져오세요.")
        except DartError as exc:
            st.session_state.pop(candidate_key, None)
            st.warning(str(exc))

    candidates = st.session_state.get(candidate_key) or []
    if not candidates:
        return

    if len(candidates) > 1:
        labels = [f"{row['corp_name']} · {row['corp_code']} ({row.get('stock_code') or '비상장'})" for row in candidates]
        selected_label = st.selectbox("DART 법인번호 확인", labels, key=choice_key)
        selected = candidates[labels.index(selected_label)]
    else:
        selected = candidates[0]
        st.caption(f"DART 법인: {selected['corp_name']} · 고유번호 {selected['corp_code']}")

    # A later selection cannot reuse a preview from another corp code.
    if current_preview.get("corp_code") != selected["corp_code"]:
        current_preview = {}

    if st.button("선택한 법인의 기업개황 가져오기", key=f"signed_in_dart_fetch_{scope}",
                 type="primary", use_container_width=True):
        try:
            api_key = str(st.secrets.get("DART_API_KEY", "") or "").strip()
            if not api_key:
                raise DartError("DART 인증키가 설정되지 않았습니다.")
            profile = fetch_company_basics(
                api_key, selected["corp_code"], name, date.today().year - 1
            )
            if not profile.get("basic_source"):
                st.warning("DART 기업개황을 가져오지 못했습니다. 나중에 다시 조회해 주세요.")
            else:
                st.session_state[preview_key] = {
                    "company_name": name, "corp_code": selected["corp_code"],
                    "profile": profile, "retrieved_at": date.today().isoformat(),
                }
                st.rerun()
        except (DartError, ValueError) as exc:
            st.warning(str(exc))

    current_preview = st.session_state.get(preview_key) or {}
    if (current_preview.get("company_name") != name
            or current_preview.get("corp_code") != selected["corp_code"]):
        return
    profile = current_preview["profile"]
    st.success(f"DART 기업개황 조회 완료 · 조회일 {current_preview['retrieved_at']}")
    st.write("**DART 업종:**", profile.get("industry") or "공시에서 확인되지 않음")
    st.write("**DART 설립일:**", profile.get("establishment_date") or "공시에서 확인되지 않음")
    st.caption("출처: Open DART 기업개황(company.json). 조회일은 자료의 공식 기준일이 아닙니다.")

    proposed = {
        field: profile[field] for field in PROFILE_FIELDS
        if not _nonempty(company_info.get(field)) and _nonempty(profile.get(field))
    }
    if not proposed:
        st.info("저장된 기본정보를 바꿀 필요가 없거나 DART에 새로 확인된 값이 없습니다. 기존 입력값은 유지됩니다.")
        return

    if st.button("비어 있는 기본정보만 저장", key=f"signed_in_dart_save_{scope}",
                 type="primary", use_container_width=True):
        try:
            # Re-read current DB values to reduce stale-session overwrites.
            response = (db.table("companies")
                        .select("company_name,industry,industry_code,industry_name,establishment_date")
                        .eq("id", company_id).limit(1).execute())
            rows = response.data or []
            if len(rows) != 1 or normalized_corp_name(rows[0].get("company_name")) != normalized_corp_name(name):
                st.error("저장된 기업과 현재 DART 기업을 확인할 수 없어 저장하지 않았습니다.")
                return
            fresh = rows[0]
            changes = {
                field: profile[field] for field in PROFILE_FIELDS
                if not _nonempty(fresh.get(field)) and _nonempty(profile.get(field))
            }
            if changes:
                db.table("companies").update(changes).eq("id", company_id).execute()
            updated = merge_missing_company_fields(company_info, changes)
            company_data["company_info"] = updated
            st.session_state["company_data"] = company_data
            st.session_state[f"dart_overview_retrieved_at_{scope}"] = current_preview["retrieved_at"]
            st.session_state.pop(preview_key, None)
            st.success("비어 있던 기본정보를 저장했습니다. 기존 입력값과 다른 기업의 자료는 변경하지 않았습니다.")
            st.rerun()
        except Exception as exc:
            st.error(f"기업 기본정보 저장 실패 ({type(exc).__name__}). 저장 권한과 연결을 확인해 주세요.")
