"""DART enterprise-analysis controls must be visible without API delays."""
import ast
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]


class DartAnalysisControlTests(unittest.TestCase):
    def test_list_lookup_is_explicit_and_nonblocking_on_page_render(self):
        source=(ROOT/"dart_disclosure_ui.py").read_text(encoding="utf-8")
        ast.parse(source)
        self.assertIn('st.button("DART 사업보고서 목록 조회"',source)
        self.assertIn('filings_key = f"c_dart_filings_{scope}"',source)
        self.assertIn('if st.button("DART 사업보고서 목록 조회"',source)
        self.assertIn('filings = _annual_index(key, code)',source)
        self.assertIn('if not stored:',source)
        before=source.split('if st.button("DART 사업보고서 목록 조회"')[0]
        self.assertNotIn('filings = _annual_index(key, code)',before)

    def test_pending_local_company_not_accepted_as_verified(self):
        s=(ROOT/"dart_disclosure_ui.py").read_text(encoding="utf-8")
        self.assertIn('st.session_state.get(f"dart_verified_corp_{scope}")',s)
        self.assertNotIn('choices = st.session_state.get(f"dart_matches_{scope}")',s)

    def test_page_render_never_automatically_refreshes_missing_staff(self):
        s=(ROOT/"app_pages/analysis.py").read_text(encoding="utf-8")
        self.assertNotIn('with st.spinner("DART 기업 기본정보 확인 중...")', s)
        self.assertIn('if st.button("기본정보 다시 조회"', s)

    def test_sector_benchmark_reuses_verified_industry_without_live_api(self):
        s=(ROOT/"inline_benchmark_ui.py").read_text(encoding="utf-8")
        ast.parse(s)
        self.assertIn('code = str(info.get("industry_code") or "").strip()',s)
        self.assertNotIn('profile = official_profile(dart_key, verified["corp_code"])',s)
        self.assertIn('if not st.session_state.get(f"bok_explicit_ecos_{scope}", False):',s)

    def test_company_controls_precede_expensive_finance_detail(self):
        s=(ROOT/"app_pages/analysis.py").read_text(encoding="utf-8")
        ast.parse(s)
        self.assertIn('analysis_view = st.radio(',s)
        self.assertIn('analysis_view_key = f"analysis_priority_view_v2_{company_id}"',s)
        self.assertIn('"② 기업분석으로 바로 이동 →"',s)
        self.assertIn('"재무분석 완료 → ② 기업분석으로 진행"',s)
        self.assertIn('st.session_state[analysis_view_key] = "② 기업분석"',s)
        self.assertLess(s.index('"② 기업분석으로 바로 이동 →"'),s.index('supabase.table("financial_analyses")'))
        self.assertLess(s.index('"② 기업분석으로 바로 이동 →"'),s.index('render_financial_metrics_with_sector('))
        self.assertIn('if analysis_view == "① 재무분석 상세":',s)
        self.assertIn('["② 기업분석", "① 재무분석 상세"] if financial_result',s)
        self.assertLess(s.index('if analysis_view == "① 재무분석 상세":'),
                        s.index('render_financial_metrics_with_sector('))
        self.assertIn('st.subheader("② 기업분석")',s)

    def test_ai_button_always_rendered_when_no_result(self):
        s=(ROOT/"app_pages/analysis.py").read_text(encoding="utf-8")
        ast.parse(s)
        self.assertIn('"② AI 기업분석 실행", type="primary", disabled=not can_run_c',s)
        self.assertIn('elif not source_text.strip() and source_mode == "dart":',s)
        self.assertIn('"① 사업내용 가져오기"',(ROOT/"dart_disclosure_ui.py").read_text(encoding="utf-8"))


if __name__=="__main__":
    unittest.main()
