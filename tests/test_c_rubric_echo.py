"""C review caution rubric-echo protection, using actual displayed outputs."""
import unittest
from pathlib import Path

from analysis_modules.c_review import (
    ASSESSMENT_CRITERIA, is_rubric_caution_echo, rubric_prompt,
)


class CRubricEchoTests(unittest.TestCase):
    def test_all_five_generic_caution_examples_are_flagged(self):
        for category, spec in ASSESSMENT_CRITERIA.items():
            with self.subTest(category=category):
                self.assertTrue(
                    is_rubric_caution_echo(category, spec["caution"])
                )

    def test_specific_company_observation_is_not_flagged(self):
        self.assertFalse(is_rubric_caution_echo(
            "technology", "핵심 의료영상 모델의 성능 검증 계약서가 원문에서 확인되지 않음"
        ))
        self.assertFalse(is_rubric_caution_echo(
            "growth_prospects", "2025년 말 현금흐름 악화가 재무제표에 표시됨"
        ))

    def test_missing_invalid_categories_are_never_flagged(self):
        self.assertFalse(is_rubric_caution_echo(None, "출원만 존재"))
        self.assertFalse(is_rubric_caution_echo("technology", ""))
        self.assertFalse(is_rubric_caution_echo("does_not_exist", "확인 필요"))

    def test_future_c_prompt_requests_evidence_not_rubric_copy(self):
        prompt = rubric_prompt()
        self.assertIn("그대로 복사하지 마세요", prompt)
        self.assertIn("assessment_details의 caution", prompt)
        self.assertIn("evidence", prompt)

    def test_current_ui_identifies_generic_examples_without_rewriting_saved_results(self):
        app = (Path(__file__).resolve().parents[1] / "app_pages" / "analysis.py"
               ).read_text(encoding="utf-8")
        self.assertIn("is_rubric_caution_echo(key, caution)", app)
        self.assertIn("검증 예시(미확인)", app)
        self.assertIn("item.get(\"caution\")", app)


if __name__ == "__main__":
    unittest.main()
