"""Client-facing C analysis flow: one next action, no repeated helper paragraphs.

Static, no external Gemini or DART calls; confirms existing provenance and
user-triggered AI invocation are preserved by the UI refactor.
"""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
ANALYSIS = (ROOT / "app_pages/analysis.py").read_text(encoding="utf-8")
SOURCE = (ROOT / "dart_disclosure_ui.py").read_text(encoding="utf-8")


class SimpleCFlowTests(unittest.TestCase):
    def test_official_dart_is_default_and_fallbacks_remain_available(self):
        ast.parse(SOURCE)
        self.assertIn('options = ["DART 사업보고서"]', SOURCE)
        self.assertIn('options.append("업로드 PDF")', SOURCE)
        self.assertIn('options.append("재무정보만")', SOURCE)
        self.assertIn('choice_key = f"c_dart_source_choice_v2_{scope}"', SOURCE)
        self.assertIn("key=choice_key", SOURCE)
        self.assertIn('key=f"c_dart_annual_filing_v2_{scope}"', SOURCE)
        self.assertNotIn("**분석 자료 선택**", SOURCE)
        self.assertNotIn("사업내용을 가져오면 기업분석을 시작할 수 있습니다.", SOURCE)

    def test_import_is_one_step_and_report_metadata_is_optional(self):
        self.assertIn('"① 사업내용 가져오기"', SOURCE)
        self.assertIn('with st.expander("공시 원문·상세정보"', SOURCE)
        self.assertIn('st.success("① 사업내용 준비 완료")', SOURCE)
        self.assertIn('st.link_button("DART 공시 원문 열기"', SOURCE)
        self.assertIn("existing.get(\"rcept_no\") == picked[\"rcept_no\"]", SOURCE)
        self.assertIn('download_selected_business_source(', SOURCE)
        self.assertIn("expected_year=expected_year", SOURCE)
        self.assertIn('if not source:', SOURCE)
        self.assertIn('return {"mode": "dart", "document": source}', SOURCE)

    def test_c_action_is_clear_with_no_duplicate_empty_state_notices(self):
        ast.parse(ANALYSIS)
        self.assertIn('st.subheader("② 기업분석")', ANALYSIS)
        self.assertIn('"② AI 기업분석 실행"', ANALYSIS)
        self.assertIn('disabled=not can_run_c', ANALYSIS)
        self.assertIn('use_container_width=True', ANALYSIS)
        self.assertIn('with st.expander("다시 분석·AI 설정"', ANALYSIS)
        self.assertLess(ANALYSIS.index('"② AI 기업분석 실행"'), ANALYSIS.index('with st.expander("다시 분석·AI 설정"'))
        self.assertNotIn("아직 기업분석 결과가 없습니다.", ANALYSIS)
        self.assertNotIn("분석 버튼을 다시 누르더라도 원본이 같으면 기존 결과를 재사용합니다.", ANALYSIS)
        self.assertNotIn("사업보고서를 선택한 다음 위의", ANALYSIS)
        self.assertIn("source_text_fingerprint", ANALYSIS)
        self.assertIn("financial_context_fingerprint", ANALYSIS)

    def test_completed_financial_metrics_remain_visible_in_company_stage(self):
        tree = ast.parse(ANALYSIS)
        branch = next(node for node in tree.body if isinstance(node, ast.If)
                      and ast.unparse(node.test) == "financial_complete and analysis_stage == 'company'")
        body = ast.get_source_segment(ANALYSIS, branch)
        self.assertIn("render_financial_metrics_with_sector(financial_result, company_info, company_id)", body)
        self.assertLess(body.index("render_financial_metrics_with_sector(financial_result"),
                        body.index('st.subheader("② 기업분석")'))
        self.assertIn("st.table(rows)", body)
        self.assertNotIn("render_financial_entry(", body)

    def test_compact_dart_has_one_user_action_and_matching_year(self):
        tree = ast.parse(SOURCE)
        matching = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_matching_filings")
        import re
        env = {"re": re}
        exec(compile(ast.Module(body=[matching], type_ignores=[]), "<matching>", "exec"), env)
        reports = [
            {"corp_code": "12345678", "year": 2025, "rcept_no": "20260323001029", "rcept_dt": "20260323"},
            {"corp_code": "12345678", "year": 2025, "rcept_no": "20260318000657", "rcept_dt": "20260318"},
            {"corp_code": "12345678", "year": 2024, "rcept_no": "20250323001029", "rcept_dt": "20250323"},
            {"corp_code": "87654321", "year": 2025, "rcept_no": "20260423001029", "rcept_dt": "20260423"},
        ]
        self.assertEqual([r["rcept_no"] for r in env["_matching_filings"](reports, "12345678", 2025)],
                         ["20260323001029", "20260318000657"])
        compact = SOURCE.split("def render_compact_dart_source(", 1)[1]
        self.assertEqual(compact.count("st.button("), 1)
        self.assertLess(compact.index('st.button("AI 기업분석 실행"'), compact.index("filings = _annual_index(key, code)"))
        self.assertIn("download_selected_business_source(key, code, picked, candidates, expected_year=expected_year)", compact)
        self.assertIn("needs_analysis and run_requested and can_run_c and api_key_configured", ANALYSIS)
        self.assertIn('getattr(dart_disclosure_ui, "render_compact_dart_source", None)', ANALYSIS)
        self.assertNotIn("기업분석 시작 전 위에서", ANALYSIS)

    def test_ai_request_is_user_triggered_and_review_reuse_is_safe(self):
        self.assertIn('needs_analysis = not company_result or force_analysis or not cached_result_current', ANALYSIS)
        self.assertIn('if needs_analysis and st.button(', ANALYSIS)
        self.assertIn("result = run_company_analysis(", ANALYSIS)
        self.assertIn("financial_context=financial_result if isinstance(financial_result, dict) else None", ANALYSIS)
        self.assertIn("AI가 사업보고서를 분석하고 있습니다.", ANALYSIS)
        self.assertIn('st.session_state["company_analysis_result"] = result', ANALYSIS)
        self.assertIn('if company_result and not cached_result_current:', ANALYSIS)
        self.assertIn('if financial_only_mode:', ANALYSIS)


if __name__ == "__main__":
    unittest.main()
