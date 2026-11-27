"""C팀 5항목 기준·위험 분리·현장실사/보고서 자동 회귀 테스트."""
import json
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from analysis_modules.c_review import (
    ASSESSMENT_CRITERIA, build_inspection_report_section,
    is_duplicate_question, make_question_specific, rubric_prompt,
    split_risk_and_verification,
)
from analysis_modules.company_analysis import _finalize_questions, _run_ai


class CIntegrationTests(unittest.TestCase):
    def test_five_evaluation_criteria_are_grounded(self):
        self.assertEqual(
            list(ASSESSMENT_CRITERIA),
            ["products_services", "business_model", "technology",
             "market", "growth_prospects"],
        )
        self.assertIn("고객 문제 해결력", rubric_prompt())
        self.assertIn("반복 매출", rubric_prompt())
        self.assertIn("등록 특허", rubric_prompt())
        self.assertIn("시장점유율", rubric_prompt())
        self.assertIn("운전자금", rubric_prompt())
        self.assertIn("자료에서 확인되지 않음", rubric_prompt())

    def test_business_risk_and_document_checks_are_distinct(self):
        result = {
            "risk_factors": [
                {"item": "매출 편중", "reason": "특정 거래처 매출 편중", "risk_type": "business_risk"},
                {"item": "신규 수주 근거", "reason": "계약서 확인 필요"},
                {"item": "유동성 부담", "reason": "인수대금 현금 유출", "risk_type": "business_risk"},
            ],
            "document_verifications": [
                {"item": "수주 근거", "reason": "발주서·계약서 확인 필요"},
                {"item": "수주 근거", "reason": "발주서·계약서 확인 필요"},
            ],
        }
        split_risk_and_verification(result)
        self.assertEqual(len(result["risk_factors"]), 2)
        self.assertEqual(len(result["document_verifications"]), 2)
        self.assertEqual(result["document_verifications"][0]["item"], "신규 수주 근거")

    def test_unverified_plan_is_not_declared_existing_risk(self):
        sample = {
            "risk_factors": [{
                "item": "매출 실현 및 고객 확보",
                "reason": "자료에 계획이 있어 실제 이행 수준을 확인할 필요가 있습니다.",
                "verification_needed": True,
            }, {
                "item": "매출 편중",
                "reason": "특정 거래처 매출 편중이 자료에서 확인됨",
                "verification_needed": True,
            }],
        }
        split_risk_and_verification(sample)
        self.assertEqual([x["item"] for x in sample["risk_factors"]], ["매출 편중"])
        self.assertEqual([x["item"] for x in sample["document_verifications"]],
                         ["매출 실현 및 고객 확보"])

    def test_specific_questions_and_semantic_dedup(self):
        revised = make_question_specific("향후 매출 성장 가능성은 어느 정도입니까?")
        self.assertIn("수주잔고", revised)
        company_data = {"rows": []}
        result = {
            "analysis_mode": "gemini",
            "field_inspection_questions": [
                {"category": "매출", "question": "향후 매출 성장 가능성은 어느 정도입니까?"},
                {"category": "매출", "question": "향후 매출 성장 가능성은 어느 정도입니까?"},
                {"category": "매출", "question": "주요 거래처별 매출 비중과 계약 기간을 확인해 주세요."},
            ],
            "risk_factors": [],
        }
        _finalize_questions(result, company_data)
        self.assertEqual(len(result["question_details"]), 2)
        self.assertIn("수주잔고", result["question_details"][0]["question"])
        self.assertTrue(is_duplicate_question("매출 목표 계약서 확인이 필요합니까?", [
            {"category": "매출", "question": "매출 목표 계약서 확인이 필요합니까?"}], "매출"))

    def test_report_lists_presurvey_without_field_answers(self):
        report = build_inspection_report_section(
            {
                "question_details": [
                    {"category": "매출", "question": "계약서로 확인된 매출은 얼마입니까?"},
                    {"category": "재무", "question": "운전자금 집행 일정은 언제입니까?"},
                ],
                "additional_documents": ["계약서", "발주서", "계약서"],
            },
            {},
        )
        self.assertIn("계약서로 확인된 매출", report)
        self.assertIn("운전자금 집행", report)
        self.assertIn("실사 답변: 미입력", report)
        self.assertIn("현장실사 답변 미입력", report)
        self.assertIn("AI 분석에서 제안한 추가 요청자료", report)
        self.assertIn("- 발주서", report)
        self.assertEqual(report.count("\n- 계약서\n"), 1)
        self.assertNotIn("확인 완료: 2건", report)

    def test_report_preserves_existing_field_answers(self):
        company_result = {"field_inspection_questions": ["[AI 생성 질문] 거래처 계약 조건을 확인하셨습니까?"]}
        inspection = {
            "answers": [
                {"question": "거래처 계약 조건을 확인하셨습니까?",
                 "status": "추가 확인 필요", "answer": "재계약 검토 중",
                 "evidence": "미제출"}
            ],
            "missing_documents": "계약서",
        }
        report = build_inspection_report_section(company_result, inspection)
        self.assertIn("재계약 검토 중", report)
        self.assertIn("추가 확인 필요", report)
        self.assertIn("담당자 추가 요청자료\n계약서", report)

    def test_financial_result_passed_to_C_model(self):
        fake_response = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(
                content=json.dumps({"business_analysis": {
                    "products_services": "자료에서 확인되지 않음",
                    "business_model": "", "technology": "",
                    "market": "", "growth_prospects": "",
                }})))]
        )
        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = fake_response
        finance = {
            "status": "success",
            "indicators": {"debt_ratio": 190, "operating_margin": -3.5},
            "company_scope": "test-id",
        }
        with patch("analysis_modules.company_analysis.OpenAI", return_value=fake_client):
            with patch.dict("os.environ", {"GEMINI_API_KEY": "test-placeholder"}, clear=False):
                _run_ai({"company_name": "테스트", "rows": [],
                         "raw_text": "사업의 내용", "source_sheet": "PDF"},
                        financial_context=finance)
        call = fake_client.chat.completions.create.call_args.kwargs
        sent_data = json.loads(call["messages"][1]["content"])
        self.assertEqual(sent_data["financial_analysis"]["indicators"]["debt_ratio"], 190)
        self.assertIn("C팀 5개 평가 기준", call["messages"][0]["content"])


if __name__ == "__main__":
    unittest.main()
