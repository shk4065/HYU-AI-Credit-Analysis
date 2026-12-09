"""Offline official DART peer comparison correctness and safety checks."""
import importlib
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class OfficialPeerComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fake = types.ModuleType("streamlit")
        fake.cache_data = lambda **kwargs: (lambda fn: fn)
        with patch.dict(sys.modules, {"streamlit": fake}):
            sys.path.insert(0, str(ROOT))
            try:
                cls.module = importlib.import_module("official_peer_comparison")
            finally:
                sys.path.pop(0)

    def test_math_uses_same_b_four_ratios_without_estimates(self):
        draft = {"values": {
            "revenue": {"previous": "100", "current": "120"},
            "operating_profit": {"current": "12"},
            "total_liabilities": {"current": "60"},
            "total_equity": {"current": "30"},
            "current_assets": {"current": "50"},
            "current_liabilities": {"current": "25"},
        }}
        self.assertEqual(self.module.ratios_from_dart_draft(draft), {
            "revenue_growth_rate": 20,
            "operating_margin": 10,
            "debt_ratio": 200,
            "current_ratio": 200,
        })

    def test_missing_ambiguous_values_are_unknown_not_zero(self):
        result = self.module.ratios_from_dart_draft({"values": {
            "revenue": {"previous": "0", "current": "123"},
            "operating_profit": {"current": "bad"},
            "total_liabilities": {"current": "22"},
            "total_equity": {"current": "0"},
        }})
        self.assertIsNone(result["revenue_growth_rate"])
        self.assertIsNone(result["operating_margin"])
        self.assertIsNone(result["debt_ratio"])
        self.assertIsNone(result["current_ratio"])

    def test_overview_without_corp_code_is_tied_to_requested_id(self):
        with patch.object(self.module, "_json", return_value={
            "status": "000", "corp_name": "테스트기업", "induty_code": "26110",
        }):
            got = self.module.official_profile("dummy", "00126380")
        self.assertEqual(got["corp_code"], "00126380")
        with patch.object(self.module, "_json", return_value={
            "status": "000", "corp_name": "테스트기업", "corp_code": "99999999",
            "induty_code": "26110",
        }):
            with self.assertRaises(self.module.DartError):
                self.module.official_profile("dummy", "00126380")

    def test_three_digit_dart_industry_code_is_valid(self):
        target = {"corp_code": "00126380", "induty_code": "264"}
        peer = {"corp_code": "00126381", "induty_code": "264"}
        self.assertEqual(
            self.module.verify_same_industry(target, peer, "00126380", "00126381"),
            "264",
        )

    def test_mismatch_message_shows_both_official_codes(self):
        target = {"corp_code": "00126380", "induty_code": "264"}
        peer = {"corp_code": "00126381", "induty_code": "2612"}
        with self.assertRaises(self.module.DartError) as ctx:
            self.module.verify_same_industry(target, peer, "00126380", "00126381")
        self.assertIn("264", str(ctx.exception))
        self.assertIn("2612", str(ctx.exception))
        self.assertIn("다릅니다", str(ctx.exception))

    def test_industry_checks_exact_official_company_codes(self):
        target = {"corp_code": "00126380", "induty_code": "26110"}
        peer = {"corp_code": "00126381", "induty_code": "26110"}
        self.assertEqual(self.module.verify_same_industry(
            target, peer, "00126380", "00126381"
        ), "26110")
        for industry in ("26111", "", "2611"):
            with self.subTest(industry=industry):
                peer["induty_code"] = industry
                with self.assertRaises(self.module.DartError):
                    self.module.verify_same_industry(target, peer, "00126380", "00126381")
        peer["induty_code"] = "26110"
        with self.assertRaises(self.module.DartError):
            self.module.verify_same_industry(target, peer, "00126380", "00126380")

    def test_no_implicit_other_user_db_and_api_on_explicit_action_only(self):
        code = (ROOT / "official_peer_comparison.py").read_text(encoding="utf-8")
        self.assertIn("if st.button(\"공식 기업정보·재무비율 자동 비교\"", code)
        self.assertIn("verify_same_industry(t, p", code)
        self.assertIn('financial_years', code)
        self.assertIn("saved.get(\"identity\") != identity", code)
        self.assertNotIn("get_supabase_client(", code)
        self.assertNotIn(".insert(", code)
        import ast
        ast.parse(code)


if __name__ == "__main__":
    unittest.main()
