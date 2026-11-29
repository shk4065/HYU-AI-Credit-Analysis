"""Automated draft extraction checks: all inputs are synthetic and public-safe."""
import unittest

from analysis_modules.financial_autofill import extract_financial_draft
from analysis_modules.financial_integration import build_financial_payload, run_confirmed_financial_analysis


def document(text, name="가상기업_재무제표.pdf"):
    return {"file_name": name, "text": text}


BALANCE = """
--- 가상기업_재무제표.pdf 4페이지 ---
연결재무상태표
2025년 12월 31일 현재
2024년 12월 31일 현재
(단위 : 천원)
자산
유동자산 300 400
부채
유동부채 100 200
부채총계 1,000 900
자본총계 500 600
"""

INCOME = """
--- 가상기업_재무제표.pdf 5페이지 ---
연결포괄손익계산서
제 24 (당) 기 2025년 1월 1일부터 2025년 12월 31일까지
제 23 (전) 기 2024년 1월 1일부터 2024년 12월 31일까지
(단위: 천원)
매출액 11 1,200 1,000
영업이익(손실) (30) 100
"""


class FinancialAutofillTests(unittest.TestCase):
    def test_two_year_consolidated_prefill_and_b_ratios(self):
        draft = extract_financial_draft([document(BALANCE + INCOME)])
        self.assertEqual((draft["previous_year"], draft["current_year"]), (2024, 2025))
        self.assertEqual(draft["basis"], "연결")
        self.assertEqual(draft["unit"], "천원")
        self.assertEqual(draft["values"]["revenue"], {"previous": "1,000", "current": "1,200"})
        self.assertEqual(draft["values"]["operating_profit"], {"previous": "100", "current": "(30)"})
        self.assertEqual(draft["values"]["total_liabilities"], {"previous": "900", "current": "1,000"})
        self.assertEqual(draft["sources"]["revenue"]["page"], 5)
        # Reviewer confirmation is still required by the UI before the adapter is called.
        previous_values = {key: value["previous"] for key, value in draft["values"].items()}
        current_values = {key: value["current"] for key, value in draft["values"].items()}
        payload = build_financial_payload(
            company_id="test", company_name="가상기업",
            previous_year=draft["previous_year"], current_year=draft["current_year"],
            unit=draft["unit"], previous_values=previous_values, current_values=current_values,
        )
        result = run_confirmed_financial_analysis(payload)
        self.assertEqual(result["indicators"]["revenue_growth_rate"], 20.0)
        self.assertEqual(result["indicators"]["operating_margin"], -2.5)
        self.assertIn("영업손실 발생", [risk["result"] for risk in result["risk_factors"]])

    def test_reversed_year_column_order(self):
        text = """
--- test.pdf 1페이지 ---
연결손익계산서
2024년 12월 31일
2025년 12월 31일
(단위 : 원)
매출액 800 1,200
영업이익 100 200
"""
        draft = extract_financial_draft([document(text)])
        self.assertEqual(draft["values"]["revenue"], {"previous": "800", "current": "1,200"})

    def test_numeric_columns_on_separate_lines(self):
        text = """
--- test.pdf 1페이지 ---
연결재무상태표
제 32 기 2025년 12월 31일
제 31 기 2024년 12월 31일
단위: 백만원
유동자산
7
300
250
유동부채
150
130
부채총계
990
810
자본총계
500
460
"""
        draft = extract_financial_draft([document(text)])
        self.assertEqual(draft["values"]["current_assets"], {"previous": "250", "current": "300"})
        self.assertEqual(draft["values"]["total_equity"], {"previous": "460", "current": "500"})
        self.assertEqual(draft["unit"], "백만원")

    def test_notes_and_contents_are_not_used(self):
        text = """
--- test.pdf 1페이지 ---
목차
연결재무상태표 .................................... 5
2025년 2024년
단위: 천원
부채총계 999,999 888,888

--- test.pdf 2페이지 ---
연결재무제표 주석
연결재무상태표
2025년 2024년
단위: 천원
부채총계 777,777 666,666
"""
        draft = extract_financial_draft([document(text)])
        self.assertEqual(draft["values"], {})

    def test_bare_statement_without_reporting_basis_is_not_merged(self):
        text = """
--- test.pdf 1페이지 ---
재무상태표
2025년 12월 31일
2024년 12월 31일
단위: 원
부채총계 900 800
"""
        draft = extract_financial_draft([document(text)])
        self.assertEqual(draft["values"], {})
        self.assertGreater(draft["skipped"]["unknown_basis"], 0)

    def test_conflicting_amount_not_prefilled(self):
        text = BALANCE + """
--- 가상기업_재무제표.pdf 6페이지 ---
연결재무상태표
2025년 12월 31일
2024년 12월 31일
단위: 천원
부채총계 2,000 900
"""
        draft = extract_financial_draft([document(text)])
        self.assertNotIn("total_liabilities", draft["values"])
        self.assertTrue(any("total_liabilities" in warning for warning in draft["warnings"]))
        self.assertIn("total_equity", draft["values"])

    def test_year_or_unit_missing_leaves_fields_blank(self):
        doc = """
--- test.pdf 1페이지 ---
연결재무상태표
당기 2025년 12월 31일
유동자산 999 888
"""
        draft = extract_financial_draft([document(doc)])
        self.assertFalse(draft["values"])

    def test_does_not_merge_units_between_income_and_balance(self):
        mismatch = INCOME.replace("단위: 천원", "단위: 백만원")
        draft = extract_financial_draft([document(BALANCE + mismatch)])
        self.assertTrue(draft["values"])
        # Never combine 1000 KRW and 1000 million KRW just because years match.
        self.assertFalse("revenue" in draft["values"] and "total_liabilities" in draft["values"])

    def test_no_cross_year_pair_mixing(self):
        other = INCOME.replace("2025년", "2023년").replace("2024년", "2022년")
        draft = extract_financial_draft([document(BALANCE + other)])
        self.assertTrue(draft["values"])
        self.assertFalse("revenue" in draft["values"] and "total_liabilities" in draft["values"])

    def test_empty_document_is_safe(self):
        self.assertEqual(extract_financial_draft([])["values"], {})
        self.assertEqual(extract_financial_draft([{"text": "", "file_name": "empty.pdf"}])["values"], {})


    def test_delayed_statement_title_after_annual_report_headers(self):
        """A real PDF may have a long auditor/company heading before table."""
        prefix = "\n".join("주식회사 가상제조의 사업과 연결재무제표에 대한 공시" for _ in range(22))
        text = f"""
--- test.pdf 27페이지 ---
{prefix}
연 결 재 무 상 태 표
2025년 12월 31일 현재
2024년 12월 31일 현재
(단위 : 원)
유동자산 9,500 8,400
유동부채 2,500 2,000
부채총계 4,000 3,500
자본총계 5,000 4,900
"""
        draft = extract_financial_draft([document(text)])
        self.assertEqual(draft["values"]["total_equity"], {
            "previous": "4,900", "current": "5,000"
        })
        self.assertEqual(draft["sources"]["total_equity"]["page"], 27)
        self.assertEqual(draft["diagnostic"]["statement_pages"], 1)
        self.assertEqual(draft["diagnostic"]["matched_rows"], 4)

    def test_fiscal_dates_in_dotted_format(self):
        text = """
--- test.pdf 3페이지 ---
연결손익계산서
2025. 12. 31
2024. 12. 31
단위 : 천원
매출액 100 90
영업이익 10 9
"""
        draft = extract_financial_draft([document(text)])
        self.assertEqual(draft["values"]["revenue"], {
            "previous": "90", "current": "100"
        })

    def test_diagnostics_distinguish_missing_financial_table(self):
        text = """
--- business.pdf 1페이지 ---
사업계획서
현재 매출 전망과 재무상태표에 관해 내부 검토가 진행 중입니다.
2025년 2024년
단위: 천원
매출액 50 40
"""
        draft = extract_financial_draft([document(text)])
        self.assertEqual(draft["values"], {})
        self.assertEqual(draft["diagnostic"]["documents"], 1)
        self.assertEqual(draft["diagnostic"]["keyword_pages"], 1)
        self.assertEqual(draft["diagnostic"]["statement_pages"], 0)
        self.assertIn("본문 제목", draft["warnings"][0])

    def test_diagnostics_report_no_documents(self):
        draft = extract_financial_draft([])
        self.assertEqual(draft["diagnostic"]["documents"], 0)
        self.assertIn("전달된 PDF 문서", draft["warnings"][0])

    def test_diagnostics_can_find_title_but_no_values(self):
        text = """
--- test.pdf 10페이지 ---
연결재무상태표
2025년 12월 31일 현재
2024년 12월 31일 현재
단위: 원
자산 및 부채의 상세 내용은 별첨을 참조해 주세요.
"""
        draft = extract_financial_draft([document(text)])
        self.assertEqual(draft["values"], {})
        self.assertEqual(draft["diagnostic"]["statement_pages"], 1)
        self.assertEqual(draft["diagnostic"]["eligible_pages"], 1)
        self.assertEqual(draft["diagnostic"]["matched_rows"], 0)
        self.assertIn("금액 열", draft["warnings"][0])


    def test_dart_inline_note_reference_and_spaced_labels(self):
        text = """
--- statement.pdf 10페이지 ---
연 결 재 무 상 태 표
제 30 기 2025년 12월 31일 현재
제 29 기 2024년 12월 31일 현재
(단위 : 천원)
Ⅰ. 유 동 자 산 주석 5 1,500,000 1,200,000
Ⅱ. 유 동 부 채 (주석 4, 8) 300,000 280,000
부채총계 (주석 12) 2,000,000 1,800,000
자본총계 1,000,000 900,000
"""
        draft = extract_financial_draft([document(text)])
        self.assertEqual(draft["values"]["current_assets"], {
            "previous": "1,200,000", "current": "1,500,000"
        })
        self.assertEqual(draft["values"]["current_liabilities"], {
            "previous": "280,000", "current": "300,000"
        })
        self.assertEqual(draft["values"]["total_liabilities"], {
            "previous": "1,800,000", "current": "2,000,000"
        })
        self.assertEqual(draft["diagnostic"]["label_rows"], 4)
        self.assertEqual(draft["diagnostic"]["unparsed_label_rows"], 0)

    def test_dart_note_references_on_separate_lines(self):
        text = """
--- statement.pdf 20페이지 ---
연결재무상태표
2025년 12월 31일 현재
2024년 12월 31일 현재
단위: 원
유동자산
(주석 5)
12,340,000
10,230,000
유동부채
주석(7)
900,000
800,000
자본총계
800,000
700,000
"""
        draft = extract_financial_draft([document(text)])
        self.assertEqual(draft["values"]["current_assets"], {
            "previous": "10,230,000", "current": "12,340,000"
        })
        self.assertEqual(draft["values"]["current_liabilities"], {
            "previous": "800,000", "current": "900,000"
        })

    def test_label_detected_but_amount_format_failed_diagnostics(self):
        text = """
--- statement.pdf 5페이지 ---
연결포괄손익계산서
2025년 12월 31일
2024년 12월 31일
단위 : 천원
매출액 주석 10 연결 조정으로 재기재됨
영업이익 주석 3 상세내역 참조
"""
        draft = extract_financial_draft([document(text)])
        self.assertEqual(draft["values"], {})
        self.assertEqual(draft["diagnostic"]["eligible_pages"], 1)
        self.assertEqual(draft["diagnostic"]["label_rows"], 2)
        self.assertEqual(draft["diagnostic"]["unparsed_label_rows"], 2)
        self.assertEqual(draft["diagnostic"]["matched_rows"], 0)

    def test_no_unrelated_revenue_lines_misidentified(self):
        text = """
--- statement.pdf 11페이지 ---
연결포괄손익계산서
2025년 12월 31일
2024년 12월 31일
단위: 원
매출원가 900,000 800,000
매출채권 700,000 600,000
매출총이익 500,000 400,000
영업이익률 4 3
"""
        draft = extract_financial_draft([document(text)])
        self.assertEqual(draft["values"], {})
        self.assertEqual(draft["diagnostic"]["label_rows"], 0)

    def test_uncertain_four_column_line_does_not_prefill(self):
        text = """
--- statement.pdf 4페이지 ---
연결손익계산서
2025년 2024년
(단위 : 원)
매출액 3 4 1000 800
영업이익 2 5 100 80
"""
        draft = extract_financial_draft([document(text)])
        self.assertFalse(draft["values"])
        self.assertEqual(draft["diagnostic"]["unparsed_label_rows"], 2)

    def test_ambiguous_parenthesized_amount_not_treated_as_footnote(self):
        text = """
--- statement.pdf 5페이지 ---
연결손익계산서
2025년 2024년
단위: 원
영업이익 (3) 100 200
"""
        draft = extract_financial_draft([document(text)])
        self.assertNotIn("operating_profit", draft["values"])

    def test_eligible_financial_pages_get_specific_warning_not_basis_only(self):
        text = """
--- test.pdf 9페이지 ---
연결재무상태표
2025년 12월 31일
2024년 12월 31일
단위: 원
매출액 2025년/2024년 숫자 분리로 추출 불가
"""
        draft = extract_financial_draft([document(text)])
        self.assertEqual(draft["diagnostic"]["eligible_pages"], 1)
        self.assertTrue(draft["warnings"])
        self.assertIn("금액 열", draft["warnings"][0])



if __name__ == "__main__":
    unittest.main()
