"""Regression tests using figures checked against actual public DART PDFs.

No PDF files (copyright) or private Supabase records are committed here.
Amounts are source-transcribed KRW with fiscal-year and statement type fixed.
The test verifies calculated B ratios, not automatic PDF input extraction.
"""
import unittest
from analysis_modules.financial_analysis import analyze_financials


PUBLIC_REPORTS = (
    {
        "company": "(주)제이브이엠",
        "source": "[제이브이엠]사업보고서(2025.03.21)(1).pdf",
        "balance_pdf_page": 37,  # physical PDF page; DART printed p35
        "income_pdf_page": 38,  # physical PDF page; DART printed p36
        "years": [
            dict(year=2023, revenue=157085342969, operating_profit=29770728060,
                 total_liabilities=78030231968, total_equity=179492261206,
                 current_assets=147604953486, current_liabilities=74642078718),
            dict(year=2024, revenue=159434150636, operating_profit=30675011499,
                 total_liabilities=82463755191, total_equity=202336022424,
                 current_assets=176537137910, current_liabilities=79284846765),
        ],
        "indicators": {
            "revenue_growth_rate": 1.50, "operating_margin": 19.24,
            "debt_ratio": 40.76, "current_ratio": 222.66,
        },
    },
    {
        "company": "주식회사 루닛",
        "source": "[루닛]사업보고서(2026.03.23)(2).pdf",
        "balance_pdf_page": 52,  # DART summary, physical p50; statement p52+
        "income_pdf_page": 54,  # physical p54; DART printed p50
        "years": [
            dict(year=2024, revenue=54179663335, operating_profit=-67947200428,
                 total_liabilities=270179666779, total_equity=162734811828,
                 current_assets=111882055343, current_liabilities=252412814540),
            dict(year=2025, revenue=83129295404, operating_profit=-83103910311,
                 total_liabilities=232478796926, total_equity=137432900269,
                 current_assets=55619662929, current_liabilities=212212100968),
        ],
        "indicators": {
            "revenue_growth_rate": 53.43, "operating_margin": -99.97,
            "debt_ratio": 169.16, "current_ratio": 26.21,
        },
    },
)


class PublicSourceRatioVerification(unittest.TestCase):
    def test_raw_dart_amounts_recalculate_four_indicators_for_two_companies(self):
        for case in PUBLIC_REPORTS:
            with self.subTest(company=case["company"]):
                computed = analyze_financials({
                    "company_name": case["company"],
                    "currency": "KRW",
                    "unit": "원",
                    "financials": case["years"],
                })
                self.assertEqual(computed["status"], "success")
                self.assertEqual(computed["indicators"], case["indicators"])

    def test_same_source_company_and_years_must_be_explicit(self):
        for case in PUBLIC_REPORTS:
            self.assertTrue(case["source"].endswith(".pdf"))
            years = [entry["year"] for entry in case["years"]]
            self.assertEqual(years, sorted(years))
            self.assertEqual(len(years), 2)
            self.assertTrue(all(entry["revenue"] > 0 for entry in case["years"]))


if __name__ == "__main__":
    unittest.main()
