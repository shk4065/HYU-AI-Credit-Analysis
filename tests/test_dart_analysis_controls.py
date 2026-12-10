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

    def test_sequential_finance_then_company_requires_completed_indicators(self):
        s=(ROOT/"app_pages/analysis.py").read_text(encoding="utf-8")
        ast.parse(s)
        self.assertIn('analysis_stage_key = f"analysis_stage_sequential_{company_id}"',s)
        self.assertIn('financial_result.get("status") == "success"',s)
        self.assertIn('financial_result.get("indicators")',s)
        self.assertIn('if not financial_complete:',s)
        self.assertIn('if analysis_stage == "finance":',s)
        self.assertIn('if financial_complete:',s)
        self.assertIn('"다음 단계: ② 기업분석 →"',s)
        self.assertLess(s.index('"다음 단계: ② 기업분석 →"'), s.index('financial_entry_ui.render_financial_entry('))
        self.assertIn('if financial_complete and analysis_stage == "company":',s)
        self.assertNotIn('analysis_priority_view_v2_',s)
        self.assertNotIn('"② 기업분석으로 바로 이동 →"',s)
        self.assertLess(s.index('if financial_complete and analysis_stage == "company":'),
                        s.index('render_dart_primary_source('))
        self.assertIn('← 재무분석 결과 다시 보기',s)

    def test_ai_button_always_rendered_when_no_result(self):
        s=(ROOT/"app_pages/analysis.py").read_text(encoding="utf-8")
        ast.parse(s)
        self.assertIn('"② AI 기업분석 실행", type="primary", disabled=not can_run_c',s)
        self.assertIn('elif not source_text.strip() and source_mode == "dart":',s)
        self.assertIn('"① 사업내용 가져오기"',(ROOT/"dart_disclosure_ui.py").read_text(encoding="utf-8"))


if __name__=="__main__":
    unittest.main()
