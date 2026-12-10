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

    def test_ai_button_always_rendered_when_no_result(self):
        s=(ROOT/"app_pages/analysis.py").read_text(encoding="utf-8")
        ast.parse(s)
        self.assertIn('"② AI 기업분석 실행", type="primary", disabled=not can_run_c',s)
        self.assertIn('elif not source_text.strip() and source_mode == "dart":',s)
        self.assertIn('"① 사업내용 가져오기"',(ROOT/"dart_disclosure_ui.py").read_text(encoding="utf-8"))


if __name__=="__main__":
    unittest.main()
