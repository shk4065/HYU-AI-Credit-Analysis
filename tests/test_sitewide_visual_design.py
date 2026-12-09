"""Cross-page visual hierarchy and safe formatting regression checks."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def read(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


class DesignSystemTests(unittest.TestCase):
    def test_shared_ui_module_syntax_and_safe_html(self):
        source = read("ui_design.py")
        ast.parse(source)
        self.assertIn("def global_style():", source)
        self.assertIn("def notice_card(", source)
        self.assertIn("escape(str(title))", source)
        self.assertIn("escape(label)", source)
        self.assertIn("escape(detail)", source)
        self.assertIn("escape(str(value))", source)
        self.assertIn("if kind not in", source)

    def test_accessible_mobile_compact_captions_and_risk_colors(self):
        source = read("ui_design.py")
        self.assertIn("font-size: .79rem !important", source)
        self.assertIn("min-height: 44px", source)
        self.assertIn(".service-notice-risk", source)
        self.assertIn(".service-notice-check", source)
        self.assertIn("#d7424a", source)
        self.assertIn("#d99c36", source)
        self.assertIn("prefers-color-scheme: dark", source)

    def test_all_pages_share_global_style_through_main_router(self):
        main = read("main.py")
        ast.parse(main)
        self.assertIn("from ui_design import global_style", main)
        self.assertIn("global_style()", main)
        self.assertLess(main.index("global_style()"), main.index('st.title("AI 기업진단 지원 서비스")'))

    def test_field_inspection_and_report_use_shared_cards(self):
        inspection = read("app_pages/inspection.py")
        report = read("app_pages/report.py")
        ast.parse(inspection)
        ast.parse(report)
        self.assertIn("notice_card(\"관련 사업 위험요인\"", inspection)
        self.assertIn('kind="risk"', inspection)
        self.assertIn('notice_card("보고서 품질 확인사항", quality_issues, kind="check")', report)
        self.assertIn("quality_warnings(report_text, inspection_result)", report)
        self.assertIn("secondary_note(", report)

    def test_existing_analysis_and_storage_still_present(self):
        analysis = read("app_pages/analysis.py")
        self.assertIn('_analysis_card("risk", "재무 위험요인", risks)', analysis)
        self.assertIn('_analysis_card("check", "추가 확인사항", checks)', analysis)
        self.assertIn('supabase.table("financial_analyses").insert(', analysis)
        self.assertIn('st.form(prefix + "_form")', read("app_pages/inspection.py"))
        self.assertIn('generate_pdf_bytes(edited_report, company_name)', read("app_pages/report.py"))
        self.assertIn('generate_hwpx_bytes(edited_report, company_name)', read("app_pages/report.py"))


if __name__ == "__main__":
    unittest.main()
