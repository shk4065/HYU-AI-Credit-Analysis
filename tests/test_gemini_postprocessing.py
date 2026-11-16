"""Gemini 기업분석 결과 후처리 회귀 테스트 (실제 API 호출 없음)."""
import unittest
from analysis_modules.company_analysis import _finalize_questions, _separate_test_metadata


class GeminiPostprocessingTests(unittest.TestCase):
    def setUp(self):
        self.company_data = {
            "raw_text": "본 문서는 프로그램 기능 확인을 위해 만든 허구의 기업 및 수치로 구성된 테스트 자료입니다.",
            "rows": [{"확인 내용": "신규 고객 5개사 확보 계획"}],
        }

    def test_test_document_is_not_business_risk(self):
        result = {
            "risk_factors": [
                {"item": "가상 데이터 및 테스트 문서 여부", "reason": "허구의 기업 수치"},
                {"item": "신규 고객 확보 불확실성", "reason": "계약 검증 필요"},
            ],
            "additional_documents": ["계약서", "실제 회계 장부 (본 자료는 테스트용 허구 수치이므로 실사 필요)"],
        }
        _separate_test_metadata(result, self.company_data)
        self.assertEqual(len(result["risk_factors"]), 1)
        self.assertEqual(result["risk_factors"][0]["item"], "신규 고객 확보 불확실성")
        self.assertEqual(result["additional_documents"], ["계약서"])
        self.assertIn("test_data_notice", result)

    def test_gemini_questions_are_not_padded_with_generic_six(self):
        result = {
            "analysis_mode": "gemini",
            "field_inspection_questions": [
                {"category": "매출", "question": "신규 고객 5개사의 계약 근거는?", "purpose": "검증", "related_risk": "매출"}
            ],
            "risk_factors": [],
        }
        _finalize_questions(result, self.company_data)
        self.assertEqual(len(result["question_details"]), 1)
        self.assertIn("AI 생성 질문", result["field_inspection_questions"][0])

    def test_fallback_still_has_generic_questions(self):
        result = {"analysis_mode": "fallback", "field_inspection_questions": [], "risk_factors": []}
        _finalize_questions(result, self.company_data)
        self.assertEqual(len(result["question_details"]), 6)

    def test_duplicate_ai_questions_are_deduplicated(self):
        question = {"category": "매출", "question": "매출 목표 근거는?", "purpose": "", "related_risk": ""}
        result = {"analysis_mode": "gemini", "field_inspection_questions": [question, question], "risk_factors": []}
        _finalize_questions(result, self.company_data)
        self.assertEqual(len(result["question_details"]), 1)


if __name__ == "__main__":
    unittest.main()
