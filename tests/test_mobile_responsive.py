"""Mobile layout regressions: no backend changes, equal financial information.

These checks run offline in CI and verify template structure; browser viewport
rendering should still be reviewed on an actual phone.
"""
import ast
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
MAIN = (ROOT / "main.py").read_text(encoding="utf-8")
UPLOAD = (ROOT / "app_pages/upload.py").read_text(encoding="utf-8")
DART = (ROOT / "dart_entry_ui.py").read_text(encoding="utf-8")
FINANCE = (ROOT / "financial_entry_ui.py").read_text(encoding="utf-8")
ANALYSIS = (ROOT / "app_pages/analysis.py").read_text(encoding="utf-8")
REPORT = (ROOT / "app_pages/report.py").read_text(encoding="utf-8")


class MobileLayoutTests(unittest.TestCase):
    def test_analysis_evidence_is_visible_and_never_guessed(self):
        self.assertIn("#### 분석 근거와 정보 범위", ANALYSIS)
        self.assertIn("근거 문장·출처·추론의 근거 자세히 보기", ANALYSIS)
        self.assertIn('confirmed_facts', ANALYSIS)
        self.assertIn('analysis_opinions', ANALYSIS)
        self.assertIn('제시된 자료 근거(AI 추출·독립 검증 전)', ANALYSIS)
        self.assertIn('근거 문구 미기록', ANALYSIS)
        self.assertIn('구체적 근거 미기록 · 검증 필요', ANALYSIS)
        ast.parse(ANALYSIS)

    def test_all_changed_files_parse(self):
        for path in (
            "main.py", "app_pages/upload.py", "financial_entry_ui.py",
            "dart_entry_ui.py", "ui_responsive.py", "app_pages/analysis.py",
            "app_pages/report.py",
        ):
            with self.subTest(path=path):
                ast.parse((ROOT / path).read_text(encoding="utf-8"))

    def test_mobile_styles_are_scoped_and_leave_desktop_grids(self):
        self.assertIn("@media screen and (max-width: 760px)", MAIN)
        self.assertIn(".st-key-guest_start_banner_cards", MAIN)
        self.assertIn(".st-key-mobile_financial_form", MAIN)
        self.assertIn(".st-key-mobile_report_editor textarea", MAIN)
        self.assertIn('[class*="st-key-financial_amount_mobile_"] { display: none', MAIN)
        self.assertIn('[class*="st-key-financial_amount_desktop_"] { display: none', MAIN)
        self.assertIn("min-width: 0 !important", MAIN)
        self.assertIn("word-break: keep-all", MAIN)

    def test_survey_feedback_adds_section_spacing_only_in_main_content(self):
        self.assertIn('External survey feedback (2026-12-03)', MAIN)
        self.assertIn('[data-testid="stMain"] [data-testid="stVerticalBlock"]', MAIN)
        self.assertIn('row-gap: 1.35rem', MAIN)
        self.assertIn('[data-testid="stMain"] [data-testid="stDivider"]', MAIN)
        self.assertNotIn('[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {', MAIN)

    def test_user_feedback_readable_mobile_menu_and_text(self):
        self.assertIn('External tester feedback 2026-12-09', MAIN)
        self.assertIn('[data-testid="stSidebar"] [data-testid="stPageLink"] p', MAIN)
        self.assertIn('[data-testid="stMain"] [data-testid="stCaptionContainer"]', MAIN)
        self.assertIn('font-size: 1.04rem !important', MAIN)
        self.assertIn('font-size: 1.05rem !important', MAIN)

    def test_report_dart_refresh_only_for_verified_same_corporation(self):
        self.assertIn('verified_match = bool(', REPORT)
        self.assertIn('normalized_corp_name(verified_corp.get("corp_name"))', REPORT)
        self.assertIn('len(str(verified_corp["corp_code"])) == 8', REPORT)
        self.assertIn('DART에서 업종·설립일 다시 가져오기', REPORT)
        self.assertIn('merge_missing_company_fields(company_info, official)', REPORT)
        # Report refresh is read-only, not a silent write to Supabase.
        start = REPORT.index('if missing_report_basics and verified_match:')
        stop = REPORT.index('company_name = _display_basic(', start)
        self.assertNotIn('.table("companies").update(', REPORT[start:stop])

    def test_two_entry_modes_and_back_button_remain(self):
        self.assertIn('"DART 공시로 시작 (PDF 불필요)"', UPLOAD)
        self.assertIn('"파일 업로드로 시작 (PDF·워드·한글·텍스트)"', UPLOAD)
        self.assertIn('key="guest_start_banner_cards"', UPLOAD)
        self.assertIn('if guest_upload_method == "dart":', UPLOAD)
        self.assertIn('st.session_state.pop("guest_upload_method", None)', UPLOAD)
        self.assertIn('st.stop()', UPLOAD)

    def test_mobile_financial_entries_stay_paired_by_metric(self):
        self.assertIn('with st.container(key="mobile_financial_form"):', FINANCE)
        self.assertIn('with st.form("b_financial_form_" + scope)', FINANCE)
        self.assertIn('for field, label in METRIC_FIELDS:\n                    col_prev, col_curr = st.columns(2)', FINANCE)
        self.assertIn("build_financial_payload(", FINANCE)
        self.assertIn("run_confirmed_financial_analysis(payload)", FINANCE)
        self.assertIn('st.session_state["financial_analysis_result"] = result', FINANCE)

    def test_mobile_tables_keep_exact_values_from_the_same_rows(self):
        import importlib.util
        import sys
        from types import ModuleType
        # CI runs UI checks without installing Streamlit, so provide a
        # no-network stub for the renderer-only unit test.
        fake_streamlit = ModuleType("streamlit")
        with patch.dict(sys.modules, {"streamlit": fake_streamlit}):
            spec = importlib.util.spec_from_file_location(
                "_test_ui_responsive", ROOT / "ui_responsive.py",
            )
            ui_responsive = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(ui_responsive)
        container = MagicMock()
        container.__enter__.return_value = None
        container.__exit__.return_value = False
        rows = [{
            "항목": "매출액",
            "2024년": "100,000,000원", "2025년": "162,349,945,455원",
            "근거 계정명": "매출액",
        }]
        with patch.object(ui_responsive.st, "container", return_value=container, create=True) as boxed, \
             patch.object(ui_responsive.st, "dataframe", create=True) as grid, \
             patch.object(ui_responsive.st, "markdown", create=True) as markdown, \
             patch.object(ui_responsive.st, "caption", create=True) as caption:
            ui_responsive.render_financial_amounts(
                rows, name="example", previous_key="2024년", current_key="2025년",
                details=("근거 계정명",),
            )
        grid.assert_called_once()
        self.assertEqual(grid.call_args.args[0], rows)
        self.assertIn("2025년: 162,349,945,455원",
                      "\n".join(call.args[0] for call in markdown.call_args_list))
        self.assertIn("2024년: 100,000,000원",
                      "\n".join(call.args[0] for call in caption.call_args_list))
        keys = [call.kwargs.get("key", "") for call in boxed.call_args_list]
        self.assertIn("financial_amount_desktop_example", keys)
        self.assertIn("financial_amount_mobile_example", keys)

    def test_mobile_amount_cards_used_in_dart_and_pdf_preview(self):
        self.assertIn('name=f"dart_summary_{scope}"', DART)
        self.assertIn('name=f"dart_exact_{scope}"', DART)
        self.assertIn('name=f"pdf_summary_{scope}"', FINANCE)
        self.assertIn('name=f"pdf_exact_{scope}"', FINANCE)
        self.assertIn("compact_amount(", DART)
        self.assertIn("exact_amount(", DART)
        self.assertIn('st.session_state[f"dart_applied_{scope}"]', DART)

    def test_metrics_and_report_actions_remain_available(self):
        self.assertIn('render_financial_metrics_with_sector(financial_result, company_info, company_id)', ANALYSIS)
        inline = (ROOT / "inline_benchmark_ui.py").read_text(encoding="utf-8")
        self.assertIn('with st.container(key="mobile_financial_metrics"):', inline)
        self.assertIn('class="bok-compare"', inline)
        self.assertIn('aria-label="재무비율 및 한국은행 공식 업종 평균 비교"', inline)
        self.assertIn('grid-template-columns:', inline)
        self.assertIn('bok-difference', inline)
        ast.parse(inline)
        self.assertIn('with st.container(key="mobile_report_editor"):', REPORT)
        self.assertIn('key=f"report_editor_{company_id}_{report_hash}"', REPORT)
        self.assertIn("use_container_width=True", REPORT)
        self.assertIn("st.download_button(", REPORT)


if __name__ == "__main__":
    unittest.main()
