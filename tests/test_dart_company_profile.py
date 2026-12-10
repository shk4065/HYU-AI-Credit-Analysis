"""Offline tests for DART company overview and annual staff counts."""
import unittest
from unittest.mock import patch

from analysis_modules.dart_api import DartError
from analysis_modules.dart_company_profile import (
    fetch_company_basics, merge_missing_company_fields,
    parse_annual_employee, parse_company_overview, readable_industry, display_industry_fields, _ksic_labels,
)

CODE = "00447487"
NAME = "제주반도체"
YEAR = 2025


def emp(sector, gender, count, **kw):
    return {"corp_code": CODE, "corp_name": "제주반도체",
            "fo_bbm": sector, "sexdstn": gender, "sm": count,
            "stlm_dt": "2025-12-31", "rcept_no": "20260323001029", **kw}


class DartCompanyProfileTests(unittest.TestCase):
    def test_overview_populates_industry_code_and_valid_foundation(self):
        data = {"status": "000", "corp_name": "주식회사 제주반도체",
                "induty_code": "2611", "est_dt": "20000404"}
        profile = parse_company_overview(data, CODE, NAME)
        self.assertIn("전자집적회로 제조업", profile["industry"])
        self.assertIn("2611", profile["industry"])
        self.assertEqual(profile["establishment_date"], "2000-04-04")
        self.assertEqual(profile["source_corp_code"], CODE)

    def test_hl_mando_exchange_name_and_legal_name_match_only_verified_identity(self):
        from analysis_modules.dart_company_profile import normalized_corp_name
        self.assertEqual(normalized_corp_name("hl만도"), normalized_corp_name("에이치엘만도(주)"))
        data = {"status": "000", "corp_name": "에이치엘만도(주)",
                "stock_code": "204320", "est_dt": "20140902"}
        p = parse_company_overview(data, "01042775", "HL만도", expected_stock_code="204320")
        self.assertEqual(p["source_corp_code"], "01042775")
        self.assertEqual(p["establishment_date"], "2014-09-02")
        for code, stock in (("00000001", "204320"), ("01042775", "000001"), ("01042775", "")):
            with self.subTest(code=code, stock=stock), self.assertRaises(DartError):
                parse_company_overview(dict(data, stock_code=stock), code, "HL만도")
        for wrong in ("HL홀딩스", "HL만도서비스", "만도"):
            with self.subTest(wrong=wrong), self.assertRaises(DartError):
                parse_company_overview(data, "01042775", wrong)
        with self.assertRaises(DartError):
            parse_company_overview(dict(data, corp_code="00000001"), "01042775", "HL만도")

    def test_general_listed_legal_name_and_official_stock_name(self):
        from analysis_modules.dart_company_profile import verified_company_identity, verified_company_name_matches
        row = {"corp_code":"12345678", "corp_name":"ABC테크", "stock_code":"123456"}
        raw = {"status":"000", "corp_name":"에이비씨테크 주식회사", "stock_name":"ABC테크", "stock_code":"123456"}
        profile = parse_company_overview(raw, row["corp_code"], row["corp_name"], expected_stock_code=row["stock_code"])
        identity = verified_company_identity(row, profile)
        self.assertTrue(verified_company_name_matches(identity,"에이비씨테크㈜"))
        self.assertTrue(verified_company_name_matches(identity,"ABC테크"))
        self.assertFalse(verified_company_name_matches(identity,"ABC테크홀딩스"))
        self.assertFalse(verified_company_name_matches({"corp_name":"ABC테크","corp_code":"87654321"},"에이비씨테크"))
        self.assertEqual(profile["official_company_name"],raw["corp_name"])
        with self.assertRaises(DartError):
            parse_company_overview(raw, row["corp_code"], row["corp_name"], expected_stock_code="654321")
        with self.assertRaises(DartError):
            parse_company_overview(dict(raw, corp_code="87654321"), row["corp_code"], row["corp_name"], expected_stock_code="123456")

    def test_directory_rename_with_exact_ticker_but_not_arbitrary_nonlisted_name(self):
        raw = {"status":"000","corp_name":"새로운법인","stock_name":"새로운종목","stock_code":"123456"}
        result = parse_company_overview(raw,"12345678","이전상장명",expected_stock_code="123456")
        self.assertIn("이전상장명",result["verified_names"])
        with self.assertRaises(DartError):
            parse_company_overview(raw,"12345678","이전상장명")
        with self.assertRaises(DartError):
            parse_company_overview(dict(raw,stock_code=""),"12345678","이전상장명",expected_stock_code="123456")
        with self.assertRaises(DartError):
            parse_company_overview(dict(raw,stock_code=""),"12345678","새로운종목")

    def test_all_parent_codes_are_loaded_without_guessing_child(self):
        from collections import Counter
        counts = Counter(map(len, _ksic_labels()))
        self.assertEqual(counts[3], 234)
        self.assertEqual(counts[4], 501)
        self.assertEqual(readable_industry("661"), "금융 지원 서비스업 (업종코드 661)")
        self.assertEqual(readable_industry("2611"), "전자집적회로 제조업 (업종코드 2611)")
        self.assertIn("금융 지원 서비스업", readable_industry("66199"))
        self.assertEqual(readable_industry("011"), "작물 재배업 (업종코드 011)")
        self.assertEqual(readable_industry("9999"), "DART 업종코드 9999")

    def test_existing_code_only_labels_enriched_read_only(self):
        original = {"industry": "DART 업종코드 661", "industry_code": "661",
                    "industry_name": "DART 업종코드 661", "company_name": "NHN KCP"}
        shown = display_industry_fields(original)
        self.assertEqual(shown["industry"], "금융 지원 서비스업 (업종코드 661)")
        self.assertEqual(shown["industry_name"], shown["industry"])
        self.assertEqual(original["industry"], "DART 업종코드 661")
        self.assertEqual(merge_missing_company_fields(original, {})["industry"], shown["industry"])
        self.assertEqual(display_industry_fields({"industry": "담당자 수동 업종", "industry_code": "661"})["industry"], "담당자 수동 업종")
        conflict = {"industry": "DART 업종코드 661", "industry_code": "264"}
        self.assertEqual(display_industry_fields(conflict), conflict)
        self.assertEqual(display_industry_fields({"industry": "DART 업종코드 661"})["industry_code"], "661")

    def test_dart_three_digit_industry_is_valid(self):
        data = {"status": "000", "corp_name": NAME,
                "induty_code": "264", "est_dt": "20000404"}
        profile = parse_company_overview(data, CODE, NAME)
        self.assertEqual(profile["industry_code"], "264")
        self.assertIn("264", profile["industry"])
        self.assertTrue(readable_industry("264"))

    def test_different_company_and_invalid_dates_refused(self):
        data = {"status": "000", "corp_name": "다른법인",
                "est_dt": "20000404", "induty_code": "2611"}
        with self.assertRaisesRegex(DartError, "회사명"):
            parse_company_overview(data, CODE, NAME)
        data["corp_name"] = "(주)제주반도체"
        data["est_dt"] = "20250231"
        self.assertEqual(parse_company_overview(data, CODE, NAME)["establishment_date"], "")
        self.assertIn("DART 업종코드", readable_industry("9999"))

    def test_staff_grand_total_preferred_over_gender_rows(self):
        payload = {"status": "000", "list": [
            emp("반도체", "남", "88"),
            emp("반도체", "여", "51"),
            emp("합계", "합계", "139"),
            emp("합계", "합계", "139"),
        ]}
        result = parse_annual_employee(payload, CODE, YEAR)
        self.assertEqual(result["employee_count"], "139")
        self.assertEqual(result["employee_count_reference_date"], "2025-12-31")
        self.assertTrue(result["employee_count_source_url"].endswith("20260323001029"))

    def test_explicit_total_with_blank_gender_is_safe(self):
        payload = {"status": "000", "list": [
            emp("반도체", "남", "88"),
            emp("반도체", "여", "51"),
            emp("합계", "-", "139"),
        ]}
        self.assertEqual(parse_annual_employee(payload, CODE, YEAR)["employee_count"], "139")

    def test_gender_rows_sum_without_subtotal_double_counting(self):
        payload = {"status": "000", "list": [
            emp("사업1", "남", "72"),
            emp("사업1", "여", "24"),
            emp("사업2", "남", "31"),
            emp("사업2", "여", "12"),
        ]}
        self.assertEqual(parse_annual_employee(payload, CODE, YEAR)["employee_count"], "139")
        payload["list"].append(emp("사업1", "합계", "96"))
        self.assertFalse(parse_annual_employee(payload, CODE, YEAR))  # ambiguous mixed layouts

    def test_conflicting_total_or_wrong_company_or_wrong_year_is_not_reported(self):
        bad_total = {"status": "000", "list": [
            emp("합계", "합계", "139"),
            emp("합계", "합계", "140"),
        ]}
        self.assertEqual(parse_annual_employee(bad_total, CODE, YEAR), {})
        foreign = {"status": "000", "list": [{
            "corp_code": "11111111", "fo_bbm": "합계", "sexdstn": "합계",
            "sm": "139", "stlm_dt": "2025-12-31",
        }]}
        self.assertEqual(parse_annual_employee(foreign, CODE, YEAR), {})
        last_year = {"status": "000", "list": [dict(emp("합계", "합계", "139"),
                                                    stlm_dt="2024-12-31")]}
        self.assertEqual(parse_annual_employee(last_year, CODE, YEAR), {})
        not_annual = {"status": "013", "list": []}
        self.assertEqual(parse_annual_employee(not_annual, CODE, YEAR), {})

    def test_missing_staff_failure_keeps_company_basics(self):
        overview = {"status": "000", "corp_name": NAME,
                    "induty_code": "2611", "est_dt": "20000404"}
        def fetch(endpoint, key, **kwargs):
            if endpoint == "company.json":
                self.assertEqual(kwargs["corp_code"], CODE)
                return overview
            if endpoint == "empSttus.json":
                self.assertEqual(kwargs, {
                    "corp_code": CODE, "bsns_year": "2025", "reprt_code": "11011"
                })
                raise DartError("해당 조건의 공시 데이터가 없습니다.")
            self.fail("Unexpected endpoint")
        with patch("analysis_modules.dart_company_profile._json", side_effect=fetch):
            profile = fetch_company_basics("dummy", CODE, NAME, YEAR)
        self.assertEqual(profile["establishment_date"], "2000-04-04")
        self.assertEqual(profile["employee_count"], "")
        self.assertEqual(profile["basic_unavailable"], ["직원 현황"])

    def test_both_endpoints_with_safe_annual_headcount(self):
        def fetch(endpoint, key, **kwargs):
            if endpoint == "company.json":
                return {"status": "000", "corp_name": NAME,
                        "induty_code": "2611", "est_dt": "20000404"}
            return {"status": "000", "list": [emp("합계", "합계", "139")]}
        with patch("analysis_modules.dart_company_profile._json", side_effect=fetch) as mock:
            profile = fetch_company_basics("dummy", CODE, NAME, YEAR)
        self.assertEqual(mock.call_count, 2)
        self.assertEqual(profile["employee_count"], "139")
        self.assertEqual(profile["employee_count_reference_date"], "2025-12-31")
        self.assertEqual(profile["industry_code"], "2611")

    def test_merger_preserves_manual_value_and_adds_missing_metadata(self):
        old = {"company_name": NAME, "industry": "담당자 수동 검토 업종",
               "employee_count": "", "establishment_date": ""}
        new = {"industry": "전자집적회로 제조업 (업종코드 2611)",
               "industry_code": "2611", "establishment_date": "2000-04-04",
               "employee_count": "139", "employee_count_reference_date": "2025-12-31",
               "employee_count_source": "공식", "basic_source": "DART",
               "employee_target_year": 2025}
        original = dict(old)
        merged = merge_missing_company_fields(old, new)
        self.assertEqual(merged["industry"], "담당자 수동 검토 업종")
        self.assertEqual(merged["establishment_date"], "2000-04-04")
        self.assertEqual(merged["employee_count"], "139")
        self.assertEqual(merged["employee_count_reference_date"], "2025-12-31")
        self.assertEqual(old, original)


if __name__ == "__main__":
    unittest.main()
