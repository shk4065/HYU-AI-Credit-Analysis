"""No-network regressions for display formatting and DART confirmation status."""
import unittest
from decimal import Decimal

from analysis_modules.amount_display import (
    compact_amount, exact_amount, format_input_number,
)
from analysis_modules.dart_review import (
    fingerprint, payload_matches_dart, is_dart_review_complete,
)


class FinancialDisplayTests(unittest.TestCase):
    def test_requested_very_large_krw_example(self):
        value = "162349945455"
        self.assertEqual(format_input_number(value), "162,349,945,455")
        self.assertEqual(exact_amount(value), "162,349,945,455원")
        self.assertEqual(compact_amount(value), "약 1,623.5억 원")

    def test_exact_amount_preserved_when_display_is_rounded(self):
        self.assertEqual(compact_amount("100000000"), "1억 원")
        self.assertEqual(compact_amount("100004000"), "약 1억 원")
        self.assertEqual(exact_amount("100004000"), "100,004,000원")
        self.assertEqual(compact_amount("-162349945455"), "약 -1,623.5억 원")
        self.assertEqual(compact_amount("0"), "0원")
        self.assertEqual(compact_amount(""), "확인 필요")
        self.assertEqual(exact_amount(""), "확인 필요")

    def test_mixed_units_and_large_values(self):
        self.assertEqual(compact_amount("162349.945455", "백만원"), "약 1,623.5억 원")
        self.assertEqual(compact_amount("162349945.455", "천원"), "약 1,623.5억 원")
        self.assertEqual(exact_amount("162349945.455", "천원"), "162,349,945.455천원")
        self.assertEqual(compact_amount("2000000000000"), "2조 원")
        self.assertEqual(compact_amount("12345"), "약 1.2만 원")
        self.assertEqual(compact_amount("abc"), "확인 필요")
        self.assertEqual(format_input_number("1,234.500"), "1,234.5")

    def test_display_is_not_coupled_to_calculation(self):
        from analysis_modules.financial_integration import parse_financial_amount
        original = "162349945455"
        self.assertEqual(parse_financial_amount(format_input_number(original)), 162349945455)
        self.assertEqual(parse_financial_amount(original), 162349945455)


class DartReviewStateTests(unittest.TestCase):
    def setUp(self):
        self.draft = {
            "previous_year": 2024, "current_year": 2025, "unit": "원",
            "basis": "연결", "corp_code": "01234567",
            "values": {
                "revenue": {"previous": "100000000", "current": "162349945455"},
                "total_equity": {"previous": "60000000", "current": "70000000"},
            },
        }
        self.payload = {
            "unit": "원", "financials": [
                {"year": 2024, "revenue": 100000000, "total_equity": 60000000},
                {"year": 2025, "revenue": 162349945455, "total_equity": 70000000},
            ],
        }
        self.result = {"status": "success", "company_scope": "guest-123",
                       "source": "user_reviewed_financial_values"}

    def test_review_marks_only_matching_exact_b_values(self):
        self.assertTrue(payload_matches_dart(self.payload, self.draft))
        confirmed = {
            "draft_fingerprint": fingerprint(self.draft),
            "b_fingerprint": fingerprint(self.result),
        }
        self.assertTrue(is_dart_review_complete(confirmed, self.draft, self.result, "guest-123"))
        self.assertFalse(is_dart_review_complete(confirmed, self.draft, self.result, "guest-other"))
        another_draft = {**self.draft, "corp_code": "99999999"}
        self.assertFalse(is_dart_review_complete(confirmed, another_draft, self.result, "guest-123"))

    def test_edited_numbers_and_unit_mismatch_never_mark_dart_confirmed(self):
        modified = dict(self.payload)
        modified["financials"] = [dict(row) for row in self.payload["financials"]]
        modified["financials"][1]["revenue"] = 162349945456
        self.assertFalse(payload_matches_dart(modified, self.draft))
        modified["financials"][1]["revenue"] = 162349945455
        modified["unit"] = "백만원"
        self.assertFalse(payload_matches_dart(modified, self.draft))
        result = {**self.result, "status": "error"}
        self.assertFalse(is_dart_review_complete(None, self.draft, self.result, "guest-123"))
        self.assertFalse(is_dart_review_complete({
            "draft_fingerprint": fingerprint(self.draft),
            "b_fingerprint": fingerprint(self.result),
        }, self.draft, result, "guest-123"))


if __name__ == "__main__":
    unittest.main()
