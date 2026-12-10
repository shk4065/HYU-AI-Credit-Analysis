"""Regression: guest DART company start should not stall on a full ZIP download
for well-known verified examples; existing discovery remains available.
"""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "dart_entry_ui.py").read_text(encoding="utf-8")


class GuestDartFastStartTests(unittest.TestCase):
    def test_guest_dart_title_is_short(self):
        self.assertIn('st.expander("🏦 DART 기업 바로 체험"', SRC)
        self.assertNotIn("DART 공시 기업으로 바로 체험하기 (PDF 없이 시작)", SRC)

    def test_python_syntax(self):
        ast.parse(SRC)

    def test_known_company_names_must_be_verified_against_official_dart(self):
        self.assertIn('"삼성전자": "00126380"', SRC)
        self.assertIn("def _guest_direct_match(query, api_key):", SRC)
        self.assertIn('_json("company.json", api_key, corp_code=code)', SRC)
        self.assertIn('normalized_corp_name(official_name) != name_key', SRC)
        self.assertIn('parse_company_overview(raw, code, official_name)', SRC)

    def test_one_click_exact_search_navigates_without_full_corporation_zip(self):
        fast = SRC[SRC.index("            elif direct_code:"):SRC.index("            else:\n                # Never block", SRC.index("            elif direct_code:"))]
        self.assertIn("_guest_direct_match(query, api_key)", fast)
        self.assertIn("_prepare_guest_company(selected, profile)", fast)
        self.assertNotIn("_directory(api_key)", fast)

    def test_other_company_search_remains_supported(self):
        self.assertIn("search_corporations(rows, query)", SRC)
        self.assertIn("directory_status(api_key)", SRC)
        self.assertIn('st.selectbox("공시 법인 선택"', SRC)
        self.assertIn('st.button("선택한 기업으로 분석 시작 →"', SRC)

    def test_company_directory_never_blocks_page_execution(self):
        self.assertIn('st.session_state["guest_dart_lookup_pending"] = normalized_query', SRC)
        self.assertIn('st.button("검색 결과 확인", key="guest_dart_directory_poll")', SRC)
        self.assertIn('f"dart_directory_poll_{scope}"', SRC)
        self.assertNotIn('search_corporations(_directory(api_key), query)', SRC)

    def test_no_employee_api_delays_transition(self):
        guest = SRC[SRC.index("def render_guest_dart_start():"):]
        self.assertNotIn("fetch_company_basics(", guest)
        self.assertNotIn('empSttus.json', guest)
        self.assertIn('st.switch_page("app_pages/analysis.py")', SRC)

    def test_failed_overview_still_allows_explicit_unverified_guest_start(self):
        self.assertIn('guest_dart_pending_direct', SRC)
        self.assertIn('공식 조회 없이 이 기업으로 체험 시작', SRC)
        self.assertIn('_prepare_guest_company(candidate, verified=False)', SRC)
        self.assertIn('dart_pending_corp_{new_scope}', SRC)
        self.assertIn('if verified:', SRC)
        self.assertIn('dart_pending_corp_{scope}', SRC)
        self.assertIn('DART 기업정보 다시 확인', SRC)
    def test_general_company_timeout_is_recoverable_without_misverification(self):
        self.assertIn('"guest_dart_search_failure"', SRC)
        self.assertIn('DART 검색 연결 실패:', SRC)
        self.assertIn("입력한 기업명으로 체험 시작 (공식 정보 미확인)", SRC)
        self.assertIn('"corp_code": "", "stock_code": ""', SRC)
        self.assertIn('}, verified=False)', SRC)
        self.assertIn('st.expander("DART 기업 고유번호를 알고 있다면 직접 확인"', SRC)
        self.assertIn('normalized_corp_name(official_name) != normalized_corp_name(query)', SRC)
        self.assertIn('_prepare_guest_company(confirmed, profile, verified=True)', SRC)
        self.assertIn('elif re.fullmatch(', SRC)
        self.assertIn('st.session_state["guest_dart_search_failure"]', SRC)

    def test_local_company_selection_performs_official_live_verification(self):
        self.assertIn('with st.spinner("공식 DART 기업개황 실시간 확인 중입니다..."):', SRC)
        self.assertIn('_json("company.json", api_key, corp_code=selected["corp_code"])', SRC)
        self.assertIn('normalized_corp_name(official_name) != normalized_corp_name(selected["corp_name"])', SRC)
        self.assertIn('expected_stock_code=selected.get("stock_code")', SRC)
        self.assertIn('_prepare_guest_company(confirmed, profile, verified=True)', SRC)
        self.assertIn('st.session_state["guest_dart_selection_failed"]', SRC)
        self.assertIn('_prepare_guest_company(selected, verified=False)', SRC)

    def test_guest_session_stays_ephemeral(self):
        start = SRC.index("def _prepare_guest_company(")
        end = SRC.index("def render_guest_dart_start():", start)
        body = SRC[start:end]
        self.assertIn('st.session_state["company_id"] = new_scope', body)
        self.assertIn('st.session_state["company_data"]', body)
        self.assertIn('st.session_state[f"dart_verified_corp_{new_scope}"]', body)
        for forbidden in ("get_supabase_client", ".insert(", ".upsert("):
            self.assertNotIn(forbidden, body)


if __name__ == "__main__":
    unittest.main()
