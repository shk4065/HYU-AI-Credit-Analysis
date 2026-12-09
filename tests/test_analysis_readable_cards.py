"""Static regression tests for readable, safely escaped mobile analysis cards."""
import ast
from pathlib import Path
import unittest

SOURCE = (Path(__file__).resolve().parents[1] / "app_pages" / "analysis.py").read_text(encoding="utf-8")


class AnalysisReadableCardsTests(unittest.TestCase):
    def test_source_compiles(self):
        ast.parse(SOURCE)

    def test_warning_cards_are_used_for_both_analysis_sections(self):
        for marker in (
            '_analysis_card("risk", "재무 위험요인", risks)',
            '_analysis_card("check", "추가 확인사항", checks)',
            '_analysis_card("risk", "기업 사업 위험요인", risks)',
            '_analysis_card("check", "자료 검증·추가 확인사항", verifications)',
        ):
            self.assertIn(marker, SOURCE)

    def test_unsafe_ai_text_is_escaped_before_html(self):
        self.assertIn("escape(label)", SOURCE)
        self.assertIn("escape(detail)", SOURCE)
        self.assertIn("escape(evidence)", SOURCE)
        self.assertIn("escape(str(item or \"\").strip())", SOURCE)
        self.assertIn("escape(str(text))", SOURCE)

    def test_mobile_muted_font_and_contrast_are_scoped(self):
        self.assertIn(".analysis-muted-note", SOURCE)
        self.assertIn("font-size: .78rem", SOURCE)
        self.assertIn(".analysis-risk", SOURCE)
        self.assertIn("border-color: #dc3545", SOURCE)
        self.assertIn(".analysis-check", SOURCE)
        self.assertIn("border-color: #e5a140", SOURCE)

    def test_data_and_db_write_code_still_present(self):
        self.assertIn('financial_result.get("risk_factors", [])', SOURCE)
        self.assertIn('financial_result.get("additional_checks", [])', SOURCE)
        self.assertIn('company_result.get("risk_factors") or []', SOURCE)
        self.assertIn('supabase.table("financial_analyses").insert(', SOURCE)


if __name__ == "__main__":
    unittest.main()
