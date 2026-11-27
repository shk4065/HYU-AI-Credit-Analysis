"""Regression coverage for B-team financial module integration (no database)."""
import json
import unittest

from analysis_modules.financial_integration import (
    build_financial_payload,
    parse_financial_amount,
    run_confirmed_financial_analysis,
)


class FinancialIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.args = {
            "company_id": "test-company-uuid",
            "company_name": "테스트기업",
            "previous_year": 2024,
            "current_year": 2025,
            "unit": "천원",
            "previous_values": {
                "revenue": "1,000", "operating_profit": "100",
                "total_liabilities": "500", "total_equity": "500",
                "current_assets": "300", "current_liabilities": "150",
            },
            "current_values": {
                "revenue": "1,200", "operating_profit": "60",
                "total_liabilities": "800", "total_equity": "400",
                "current_assets": "200", "current_liabilities": "200",
            },
        }

    def test_b_ratios_and_risks(self):
        payload = build_financial_payload(**self.args)
        result = run_confirmed_financial_analysis(payload)
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["indicators"]["revenue_growth_rate"], 20)
        self.assertEqual(result["indicators"]["operating_margin"], 5)
        self.assertEqual(result["indicators"]["debt_ratio"], 200)
        self.assertEqual(result["indicators"]["current_ratio"], 100)
        risk_names = [r["result"] for r in result["risk_factors"]]
        self.assertIn("영업이익률 하락", risk_names)
        self.assertIn("부채비율 상승", risk_names)
        self.assertIn("유동비율 하락", risk_names)
        self.assertEqual(result["company_scope"], "test-company-uuid")
        self.assertEqual(result["source"], "user_reviewed_financial_values")
        json.dumps(result, ensure_ascii=False)

    def test_accounting_negatives_and_blank(self):
        self.assertEqual(parse_financial_amount("(1,200)"), -1200)
        self.assertIsNone(parse_financial_amount(""))
        self.assertEqual(parse_financial_amount("1,234.5"), 1234.5)
        self.assertEqual(parse_financial_amount("0"), 0)

    def test_invalid_input_rejected(self):
        for raw in ("--1", "1,23", "1e20", "NaN", "기업명"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_financial_amount(raw)

    def test_same_year_rejected(self):
        self.args["current_year"] = 2024
        with self.assertRaisesRegex(ValueError, "전기는 당기보다"):
            build_financial_payload(**self.args)

    def test_unknown_unit_rejected(self):
        self.args["unit"] = "달러"
        with self.assertRaisesRegex(ValueError, "단위"):
            build_financial_payload(**self.args)

    def test_empty_values_rejected(self):
        self.args["previous_values"] = {}
        self.args["current_values"] = {}
        with self.assertRaisesRegex(ValueError, "수치를"):
            build_financial_payload(**self.args)

    def test_no_calculable_ratios_rejected(self):
        self.args["previous_values"] = {"total_equity": "150"}
        self.args["current_values"] = {"total_equity": "250"}
        payload = build_financial_payload(**self.args)
        with self.assertRaisesRegex(ValueError, "자료가 부족"):
            run_confirmed_financial_analysis(payload)


if __name__ == "__main__":
    unittest.main()
