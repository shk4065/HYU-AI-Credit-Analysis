"""No-network safety tests for guest DART financial-only C analysis."""
import unittest

from analysis_modules.dart_financial_only_c import (
    financial_only_source, constrain_financial_only_result, UNVERIFIED, BUSINESS_KEYS,
)


def b_result(scope="guest-123"):
    return {
        "status": "success", "source": "user_reviewed_financial_values",
        "company_scope": scope, "financial_years": [2024, 2025],
        "unit": "원", "indicators": {
            "revenue_growth_rate": 86.16, "operating_margin": 11.87,
            "debt_ratio": 47.94, "current_ratio": 283.28
        },
        "risk_factors": [{"item": "부채비율", "result": "상승",
                          "reason": "전기 22.36%에서 당기 47.94%로 상승했습니다."}],
        "additional_checks": ["차입금 증가 원인과 상환계획을 확인하세요."],
    }


class FinancialOnlyCTests(unittest.TestCase):
    def test_guest_uses_only_matching_verified_b_analysis(self):
        self.assertEqual(financial_only_source("guest-other", "제주반도체", b_result()), "")
        self.assertEqual(financial_only_source("uuid-real", "제주반도체", b_result("uuid-real")), "")
        unverified = b_result()
        unverified["source"] = "pdf_auto_unverified"
        self.assertEqual(financial_only_source("guest-123", "제주반도체", unverified), "")
        text = financial_only_source("guest-123", "제주반도체", b_result())
        self.assertIn("제주반도체", text)
        self.assertIn("사업의 내용", text)
        self.assertIn("86.16%", text)
        self.assertNotIn("GEMINI_API_KEY", text)

    def test_missing_data_cannot_activate_c(self):
        empty = b_result()
        empty["indicators"] = {}
        self.assertEqual(financial_only_source("guest-123", "제주반도체", empty), "")

    def test_gemini_cannot_create_business_facts_without_pdf(self):
        ai = {
            "status": "success", "analysis_mode": "gemini",
            "business_analysis": {
                k: "가상의 특허와 시장 경쟁력 보유" for k in BUSINESS_KEYS
            },
            "assessment_details": {"market": {"strength": "해외 수출", "evidence": "출처 없음"}},
            "confirmed_facts": [{"claim": "특허 100건"}],
            "analysis_opinions": [{"item": "확정된 매출 성장"}],
            "risk_factors": [{"item": "허위 시장위험", "reason": "근거 없음"}],
            "field_inspection_questions": ["허위 고객사 관련 질문"],
            "additional_documents": ["임의 문서"],
        }
        out = constrain_financial_only_result(ai, "제주반도체", b_result())
        self.assertTrue(out["financial_only"])
        self.assertTrue(all(out["business_analysis"][k] == UNVERIFIED for k in BUSINESS_KEYS))
        self.assertEqual(out["confirmed_facts"], [])
        self.assertEqual(len(out["risk_factors"]), 1)
        self.assertEqual(out["risk_factors"][0]["item"], "부채비율")
        self.assertIn("차입금 증가 원인", out["field_inspection_questions"][0])
        self.assertNotIn("특허 100건", str(out))

    def test_failed_gemini_cannot_be_published(self):
        failed = {"status": "error", "analysis_mode": "fallback"}
        self.assertIs(constrain_financial_only_result(failed, "제주반도체", b_result()), failed)
        self.assertNotIn("financial_only", failed)


if __name__ == "__main__":
    unittest.main()
