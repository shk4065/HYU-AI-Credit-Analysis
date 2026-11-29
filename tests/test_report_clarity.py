"""Report review UI regression checks; does not load Streamlit or call Gemini."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def source(path):
    return (ROOT / path).read_text(encoding="utf-8")


def load_format_indicator():
    code = source("app_pages/report.py")
    tree = ast.parse(code)
    func = next(
        node for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == "format_indicator_percent"
    )
    ns = {}
    exec(compile(ast.Module(body=[func], type_ignores=[]), "<format_indicator>", "exec"), ns)
    return ns["format_indicator_percent"]


class ReportClarityTests(unittest.TestCase):
    def test_numeric_b_financial_indicators_have_percent_units(self):
        formatter = load_format_indicator()
        self.assertEqual(formatter(53.43), "53.43%")
        self.assertEqual(formatter(-99.97), "-99.97%")
        self.assertEqual(formatter(169.16), "169.16%")
        self.assertEqual(formatter(26.21), "26.21%")
        self.assertEqual(formatter("53.43%"), "53.43%")
        self.assertEqual(formatter(None), "분석 자료 없음")
        self.assertEqual(formatter(""), "분석 자료 없음")

    def test_full_report_contains_four_formatted_financial_ratios(self):
        code = source("app_pages/report.py")
        for key in (
            "revenue_growth_rate", "operating_margin", "debt_ratio",
            "current_ratio",
        ):
            self.assertIn('format_indicator_percent(indicators.get("'+key+'"))', code)

    def test_rubric_example_cannot_be_displayed_as_confirmed_company_weakness(self):
        code = source("app_pages/report.py")
        self.assertIn("is_rubric_caution_echo(key, caution)", code)
        self.assertIn("일반 검증 예시(미확인)", code)
        self.assertIn("기업별 확인된 약점: 이 평가 기준만으로는 확인되지 않음", code)

    def test_unanswered_inspections_not_described_as_completed(self):
        code = source("app_pages/report.py")
        self.assertIn('item.get("status") == "확인 완료"', code)
        self.assertIn("담당자 입력 기준 확인 완료", code)
        self.assertIn("미확인 및 기타 상태", code)
        self.assertNotIn("현장실사 결과 {len(inspection_answers)}건이 보고서 초안에 반영", code)

    def test_ai_opinion_prompt_explicitly_qualifies_ai_derived_claims(self):
        code = source("analysis_modules/review_opinion.py")
        self.assertIn("독립적으로 실사·검증 완료된 사실이 아닙니다", code)
        self.assertIn("오탈자", code)
        self.assertIn("기업의 확정된 약점", code)


if __name__ == "__main__":
    unittest.main()
