"""DART 3-year regressions modeled on two publicly available annual-report layouts.

Synthetic numeric values avoid copying business-sensitive test materials.
"""
import unittest

from analysis_modules.dart_three_year import extract_three_year_statement_rows
from analysis_modules.financial_autofill import extract_financial_draft
from analysis_modules.financial_integration import build_financial_payload, run_confirmed_financial_analysis


LUNIT_STYLE = """
--- lunit_test.pdf 52페이지 ---
2. 연결재무제표
2-1. 연결 재무상태표
연결 재무상태표
제 13 기 2025.12.31 현재
제 12 기 2024.12.31 현재
제 11 기 2023.12.31 현재
(단위 : 원)
제 13 기    제 12 기    제 11 기
자산
유동자산 1,200,000 1,000,000 900,000
현금및현금성자산 (주5,6) 900,000 800,000 700,000
--- lunit_test.pdf 53페이지 ---
자산총계 4,200,000 4,000,000 3,900,000
부채
유동부채 250,000 200,000 150,000
부채총계 600,000 500,000 450,000
자본
자본총계 1,100,000 1,000,000 950,000

2-2. 연결 포괄손익계산서
연결 포괄손익계산서
제 13 기 2025.01.01 부터 2025.12.31 까지
제 12 기 2024.01.01 부터 2024.12.31 까지
제 11 기 2023.01.01 부터 2023.12.31 까지
(단위 : 원)
제 13 기       제 12 기      제 11 기
영업수익 (주26,35) 500,000 450,000 400,000
--- lunit_test.pdf 54페이지 ---
영업비용 (주27) 530,000 460,000 470,000
영업이익(손실) (30,000) (10,000) (70,000)
금융수익 1,000 2,000 3,000
2-3. 연결 자본변동표
연결 자본변동표
"""


JVM_STYLE = """
--- jvm_test.pdf 34페이지 ---
2. 연결재무제표
2-1. 연결 재무상태표
연결 재무상태표
제 28 기 2023.12.31 현재
제 27 기 2022.12.31 현재
제 26 기 2021.12.31 현재
(단위 : 원)
제 28 기   제 27 기   제 26 기
유동자산 450,000 400,000 390,000
--- jvm_test.pdf 35페이지 ---
유동부채 150,000 140,000 135,000
부채총계 200,000 190,000 180,000
자본총계 100,000 90,000 80,000
--- jvm_test.pdf 36페이지 ---
2-2. 연결 손익계산서
연결 손익계산서
제 28 기 2023.01.01 부터 2023.12.31 까지
제 27 기 2022.01.01 부터 2022.12.31 까지
제 26 기 2021.01.01 부터 2021.12.31 까지
(단위 : 원)
제 28 기  제 27 기  제 26 기
매출액 980,000 820,000 650,000
매출원가 700,000 650,000 500,000
영업이익(손실) 100,000 95,000 60,000
"""


class DartThreeYearTests(unittest.TestCase):
    def test_lunit_2025_and_2024_from_three_columns_and_page_splits(self):
        rows = extract_three_year_statement_rows(LUNIT_STYLE, "lunit_test.pdf")
        fields = {r["field"]: r for r in rows}
        self.assertEqual(len(fields), 6)
        self.assertEqual(fields["current_assets"]["current"], "1,200,000")
        self.assertEqual(fields["total_equity"]["previous"], "1,000,000")
        self.assertEqual(fields["revenue"]["current"], "500,000")
        self.assertEqual(fields["operating_profit"]["current"], "(30,000)")
        self.assertEqual(fields["operating_profit"]["page"], 54)
        self.assertEqual((fields["revenue"]["previous_year"], fields["revenue"]["current_year"]), (2024, 2025))

        draft = extract_financial_draft([{
            "file_name": "lunit_test.pdf", "text": LUNIT_STYLE,
        }])
        self.assertEqual(draft["diagnostic"]["dart_three_year_rows"], 6)
        self.assertEqual(len(draft["values"]), 6)
        self.assertEqual(draft["unit"], "원")
        self.assertEqual(draft["source_file"], "lunit_test.pdf")
        self.assertFalse(draft["verified"])
        self.assertEqual(draft["values"]["revenue"], {
            "current": "500,000", "previous": "450,000",
        })
        self.assertEqual(draft["sources"]["operating_profit"]["page"], 54)

        prev = {field: v["previous"] for field, v in draft["values"].items()}
        cur = {field: v["current"] for field, v in draft["values"].items()}
        payload = build_financial_payload(
            company_id="synthetic-company", company_name="가상기업",
            previous_year=2024, current_year=2025, unit="원",
            previous_values=prev, current_values=cur,
        )
        result = run_confirmed_financial_analysis(payload)
        self.assertEqual(result["indicators"]["revenue_growth_rate"], 11.11)
        self.assertEqual(result["indicators"]["operating_margin"], -6.0)
        self.assertIn("영업손실 발생", [
            risk.get("result") for risk in result.get("risk_factors", [])
        ])

    def test_jvm_latest_two_years_are_2022_2023_not_2024_2025(self):
        draft = extract_financial_draft([{
            "file_name": "jvm_test.pdf", "text": JVM_STYLE,
        }])
        self.assertEqual((draft["previous_year"], draft["current_year"]), (2022, 2023))
        self.assertEqual(draft["values"]["revenue"], {
            "previous": "820,000", "current": "980,000",
        })
        self.assertEqual(draft["values"]["total_liabilities"]["current"], "200,000")
        self.assertEqual(draft["sources"]["total_liabilities"]["page"], 35)

    def test_unrelated_lines_do_not_get_misclassified(self):
        document = LUNIT_STYLE.replace("영업수익 (주26,35) 500,000 450,000 400,000",
                                       "영업수익총계 500,000 450,000 400,000")
        draft = extract_financial_draft([{"file_name":"lunit_test.pdf","text":document}])
        self.assertNotIn("revenue", draft["values"])

    def test_no_auto_fill_on_nonconsecutive_or_uncertain_years(self):
        invalid = LUNIT_STYLE.replace("2023.12.31", "2021.12.31").replace(
            "2023.01.01", "2021.01.01"
        )
        draft = extract_financial_draft([{"file_name":"lunit_test.pdf","text":invalid}])
        self.assertEqual(draft["diagnostic"]["dart_three_year_rows"], 0)

    def test_multiple_company_pdfs_are_kept_separate(self):
        draft = extract_financial_draft([
            {"file_name":"lunit_test.pdf", "text":LUNIT_STYLE},
            {"file_name":"jvm_test.pdf", "text":JVM_STYLE},
        ])
        # Equal-priority consolidated statements from different companies
        # cannot be combined; user must select an individual financial PDF.
        self.assertEqual(draft["values"], {})
        self.assertTrue(any("복수" in warning for warning in draft["warnings"]))

    def test_three_values_without_a_financial_title_are_not_accepted(self):
        text = """
--- test.pdf 1페이지 ---
사업계획서
예상 매출액
2025년 2024년 2023년
매출액 5,000 4,000 3,000
"""
        rows = extract_three_year_statement_rows(text, "test.pdf")
        self.assertFalse(rows)

    def test_four_value_row_with_note_or_extra_year_is_skipped(self):
        contaminated = LUNIT_STYLE.replace(
            "유동자산 1,200,000 1,000,000 900,000",
            "유동자산 5 1,200,000 1,000,000 900,000"
        )
        rows = extract_three_year_statement_rows(contaminated, "test.pdf")
        self.assertNotIn("current_assets", [r["field"] for r in rows])


if __name__ == "__main__":
    unittest.main()
