"""One-way, exact-period OFS fallback for official DART no-data responses."""
from analysis_modules.dart_api import DartError, fetch_annual_draft

# _json maps only official DART status 013 to this exact message.
# Do not interpret timeouts, missing accounts or malformed data as no CFS.
NO_DATA = "해당 조건의 공시 데이터가 없습니다."


def fetch_with_basis_fallback(key, corp_code, year, requested_basis, *, fetcher=None):
    fetcher = fetcher or fetch_annual_draft
    try:
        draft = fetcher(key, corp_code, year, requested_basis)
        actual = requested_basis
    except DartError as error:
        if requested_basis != "CFS" or str(error) != NO_DATA:
            raise
        try:
            draft = fetcher(key, corp_code, year, "OFS")
        except DartError as fallback:
            if str(fallback) == NO_DATA:
                raise DartError("선택한 회계연도의 연결·별도 공시 재무데이터가 모두 없습니다. 다른 연도 또는 원문 자료를 확인해 주세요.") from None
            raise DartError("연결 공시 데이터 없음 · 별도 재무정보 조회 실패: " + str(fallback)) from None
        actual = "OFS"
    if (not isinstance(draft, dict) or draft.get("corp_code") != corp_code
            or draft.get("current_year") != int(year)
            or draft.get("previous_year") != int(year) - 1
            or draft.get("basis") != ("연결" if actual == "CFS" else "별도")):
        raise DartError("조회 결과의 기업·회계연도·재무제표 기준이 일치하지 않습니다.")
    return draft, actual
