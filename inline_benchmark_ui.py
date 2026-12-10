"""Directly display certified sector averages alongside reviewed financial metrics.

No extra button or expander is needed after financial analysis. The first
official ECOS lookup is cached and a failure is memoized per browser session.
"""
import hashlib
import re
from html import escape
import streamlit as st

from analysis_modules.bok_industry_benchmark import EcosError, DISPLAY_NAMES, numeric
from analysis_modules.dart_company_profile import normalized_corp_name
from analysis_modules.bok_pdf_fallback import (get_official_pdf_2025, get_official_pdf_2025_sector, industry_labels)
from bok_benchmark_ui import cached_industry_stats
from official_peer_comparison import official_profile


def automatic_benchmark(result, info, company_id):
    scope = str(company_id or "")
    verified = st.session_state.get(f"dart_verified_corp_{scope}") or {}
    name = str(info.get("company_name") or "")
    years = result.get("financial_years") or []
    if not (isinstance(verified, dict)
            and re.fullmatch(r"\d{8}", str(verified.get("corp_code") or ""))
            and normalized_corp_name(name)
            and normalized_corp_name(name) == normalized_corp_name(verified.get("corp_name"))
            and isinstance(years, (tuple, list)) and years):
        return {"status": "unavailable", "reason": "DART 기업·회계연도 확인 필요"}
    try:
        year = max(int(y) for y in years)
    except (ValueError, TypeError):
        return {"status": "unavailable", "reason": "회계연도 확인 필요"}
    try:
        ecos_key = str(st.secrets.get("ECOS_API_KEY", "") or "").strip()
        dart_key = str(st.secrets.get("DART_API_KEY", "") or "").strip()
    except Exception:
        ecos_key, dart_key = "", ""
    if not dart_key:
        return {"status": "unavailable", "reason": "DART 인증키 등록 필요"}
    # Isolate per company and key revision; do not record secret values in state.
    key_id = hashlib.sha256((ecos_key + ":" + dart_key).encode("utf-8")).hexdigest()[:16]
    identity = (scope, verified["corp_code"], name, year, key_id, "official_pdf_2025_v1")
    state_key = f"bok_auto_sector_{scope}"
    previous = st.session_state.get(state_key) or {}
    if previous.get("identity") == identity:
        return previous
    code = ""
    try:
        # Use the official company.json industry code already checked at
        # company selection. Do not re-request company.json every rerun.
        code = str(info.get("industry_code") or "").strip()
        if not re.fullmatch(r"\d{3,5}", code):
            industry_label = str(info.get("industry") or "")
            matched = re.search(r"업종코드\s*(\d{3,5})", industry_label)
            code = matched.group(1) if matched else ""
        if not re.fullmatch(r"\d{3,5}", code):
            raise EcosError("업종코드가 확인되지 않았습니다. 기본정보 다시 조회로 공식 업종을 확인해 주세요.")
        # Official book figures take priority in 2025, avoiding ECOS outages.
        published = get_official_pdf_2025(year, code)
        if published:
            snapshot = {
                "identity": identity, "status": "success",
                "official": published["official"], "year": year,
                "industry_code": code, "source_type": "pdf",
                "sector_code": published["sector_code"],
                "sector_level": published["level"],
                "pdf_page": published["pdf_page"],
                "book_page": published["book_page"],
            }
        else:
            if not ecos_key:
                raise EcosError("해당 연도·업종의 내장 공식 통계가 없고 ECOS 인증키도 없습니다.")
            if not st.session_state.get(f"bok_explicit_ecos_{scope}", False):
                raise EcosError("해당 통계는 외부 ECOS 조회가 필요합니다. 아래 '공식 평균 재조회'를 선택해 주세요.")
            official = cached_industry_stats(ecos_key, year, code)
            if not official:
                raise EcosError("동일 연도·업종의 공식 통계 미제공")
            snapshot = {"identity": identity, "status": "success", "official": official,
                        "year": year, "industry_code": code, "source_type": "ecos"}
    except EcosError as exc:
        snapshot = {"identity": identity, "status": "unavailable",
                    "industry_code": code, "year": year, "reason": str(exc)}
    except Exception as exc:
        snapshot = {"identity": identity, "status": "unavailable",
                    "reason": f"공식 통계 연결 오류({type(exc).__name__})"}
    st.session_state[state_key] = snapshot
    return snapshot


def choose_comparison_sector(snapshot, company_id, company_name):
    """Default to the DART-derived sector; allow a searched, explicit alternative.

    The selection is presentation-only: it never changes original DART
    industry, financial calculations, the company, or the database.
    """
    current = snapshot
    year = snapshot.get("year")
    if year != 2025:
        st.caption("업종 선택 비교는 현재 공식 통계가 확보된 2025년 자료에 한해 제공됩니다.")
        return current
    try:
        names = industry_labels()
    except (OSError, ValueError):
        st.caption("공식 업종 검색 목록을 확인하지 못했습니다. 자동 비교 결과를 유지합니다.")
        return current

    base_code = str(snapshot.get("sector_code") or "")
    dart_code = str(snapshot.get("industry_code") or "")
    base_label = names.get(base_code, "공식 업종 미확인")
    label = (f"{base_code} · {base_label}" if base_code else "업종 미확인")
    st.caption(f"기본 비교: DART 등록 업종 {dart_code or '미확인'} → {label}")

    # A selectbox supports typing in the industry code or Korean name on
    # desktop and mobile. It is intentionally not inside an expander.
    scope = str(company_id or "")
    state_key = f"bok_select_industry_{scope}"
    identity_key = f"bok_select_identity_{scope}"
    selection_identity = (company_name, year, snapshot.get("identity"))
    if st.session_state.get(identity_key) != selection_identity:
        st.session_state[identity_key] = selection_identity
        st.session_state[state_key] = "__auto__"

    def display_sector(code):
        if code == "__auto__":
            return f"자동 선택 · {label}"
        return f"{code} · {names[code]}"

    selected = st.selectbox(
        "비교할 업종 검색·변경",
        options=["__auto__"] + sorted(names, key=lambda c: (c == "ALL", c)),
        format_func=display_sector,
        key=state_key,
        help="업종명 또는 코드로 검색해 선택하면 원래 기업 재무비율과 즉시 다시 비교합니다.",
    )
    if selected == "__auto__":
        return current

    published = get_official_pdf_2025_sector(year, selected)
    if not published:
        st.warning("선택한 업종의 공식 통계를 확인하지 못하여 기존 비교 결과를 유지합니다.")
        return current
    st.info(
        f"비교 기준 변경: {selected} · {names[selected]} — "
        "원래 기업의 업종이나 재무분석 결과는 변경되지 않습니다."
    )
    st.button(
        "DART 기본 업종으로 되돌리기",
        key=f"bok_reset_industry_{scope}",
        on_click=lambda: st.session_state.__setitem__(state_key, "__auto__"),
    )
    return {
        **snapshot, "status": "success", "source_type": "pdf",
        "sector_code": selected, "sector_level": "사용자 선택 비교 업종",
        "official": published["official"],
        "pdf_page": published["pdf_page"], "book_page": published["book_page"],
        "comparison_override": True,
    }


def render_financial_metrics_with_sector(result, info, company_id):
    indicators = result.get("indicators") or {}
    with st.spinner("한국은행 공식 업종 평균 확인 중 (최초 조회)..."):
        original_snapshot = automatic_benchmark(result, info, company_id)
    snapshot = choose_comparison_sector(
        original_snapshot, company_id, str(info.get("company_name") or "")
    )
    official = snapshot.get("official") or {}
    # A compact responsive four-row grid avoids four tall st.metric cards
    # and keeps each company's value alongside its official benchmark.
    cells = [
        '<div class="bok-cell bok-head">지표</div>',
        '<div class="bok-cell bok-head">분석기업</div>',
        '<div class="bok-cell bok-head">업종 평균</div>',
        '<div class="bok-cell bok-head">차이(%p)</div>',
    ]
    for code, label in DISPLAY_NAMES.items():
        own = numeric(indicators.get(code))
        item = official.get(code) or {}
        mean = numeric(item.get("value"))
        difference = f"{own - mean:+.2f}" if own is not None and mean is not None else "—"
        cells.extend([
            '<div class="bok-cell bok-label">' + escape(label) + '</div>',
            '<div class="bok-cell">' + (f"{own:.2f}%" if own is not None else "미확인") + '</div>',
            '<div class="bok-cell">' + (f"{mean:.2f}%" if mean is not None else "미확인") + '</div>',
            '<div class="bok-cell bok-difference">' + difference + '</div>',
        ])
    with st.container(key="mobile_financial_metrics"):
        st.markdown(
            '<style>'
            '.bok-compare{display:grid;grid-template-columns:minmax(94px,1.3fr) '
            'repeat(3,minmax(65px,1fr));width:100%;border:1px solid '
            'rgba(130,140,150,.24);border-radius:10px;overflow:hidden}'
            '.bok-cell{padding:10px 7px;border-bottom:1px solid '
            'rgba(130,140,150,.16);font-size:.92rem;min-width:0;overflow-wrap:anywhere}'
            '.bok-head{font-weight:650;font-size:.82rem;background:rgba(120,130,145,.08)}'
            '.bok-label{font-weight:600}.bok-difference{font-weight:650}'
            '@media(max-width:760px){.bok-cell{font-size:.78rem;padding:9px 4px}'
            '.bok-head{font-size:.72rem}.bok-compare{grid-template-columns:'
            'minmax(84px,1.3fr) repeat(3,minmax(61px,1fr))}}'
            '</style><div class="bok-compare" role="table" '
            'aria-label="재무비율 및 한국은행 공식 업종 평균 비교">'
            + ''.join(cells) + '</div>',
            unsafe_allow_html=True,
        )
    if snapshot.get("status") == "success":
        levels = sorted({str(v.get("sector") or "") for v in official.values()})
        table_codes = sorted({str(v.get("table_code")) for v in official.values() if v.get("table_code")})
        if snapshot.get("source_type") == "pdf":
            st.caption(
                f"출처: 한국은행 「2025년 기업경영분석」 공식 통계편 · "
                f"업종 {snapshot['sector_code']} ({snapshot['sector_level']}) · "
                f"PDF {snapshot['pdf_page']}쪽 / 책자 {snapshot['book_page']}~"
                f"{snapshot['book_page'] + 1}쪽 · 종합(전체 기업) 기준"
            )
            st.link_button(
                "한국은행 공식 통계편 원문 확인",
                "https://www.bok.or.kr/portal/bbs/P0000599/view.do?menuNo=200455&nttId=11065774",
            )
        else:
            st.caption(f"출처: 한국은행 ECOS · {snapshot['year']}년 · 업종 분류 {', '.join(levels)}"
                       + (f" · 통계표 {', '.join(table_codes)}" if table_codes else ""))
        if snapshot.get("comparison_override"):
            st.caption("※ 선택한 업종은 사용자가 지정한 비교 기준이며, 분석기업의 실제 DART 업종이 아닐 수 있습니다.")
        elif snapshot.get("sector_level") == "복합·상위 업종" or any(
            len(c) == 3 or "," in c or "-" in c for c in levels
        ):
            st.caption("해당 통계는 세부 업종을 포함하는 복합·상위 집계 업종입니다. 정확한 동일 기업군 평균과 구분해 주세요.")
    else:
        st.caption("업종 평균 확인 실패: " + snapshot.get("reason", "공식 자료 미제공"))
        if snapshot.get("industry_code"):
            st.caption(f"공식 DART 업종코드: {snapshot['industry_code']} · 기준연도 {snapshot['year']}년")
        if snapshot.get("year") == 2025:
            st.link_button(
                "한국은행 2025년 공식 업종별 통계 원문 확인",
                "https://www.bok.or.kr/portal/bbs/P0000599/view.do?menuNo=200455&nttId=11065774",
            )
        # No button on the successful path; failure can be retried explicitly.
        if st.button("공식 평균 재조회", key=f"bok_auto_retry_{company_id}"):
            st.session_state[f"bok_explicit_ecos_{company_id}"] = True
            st.session_state.pop(f"bok_auto_sector_{company_id}", None)
            st.rerun()
    st.caption("※ +/−는 퍼센트포인트 차이이며 우열 판정이 아닙니다. "
               "한국은행 통계 모집단과 개별 기업의 연결/별도 재무제표 기준은 다를 수 있습니다.")
