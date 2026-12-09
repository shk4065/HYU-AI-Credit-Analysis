"""Financial peer comparison uses validated, sourced manual inputs only."""
import importlib
import math
import sys
import types
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class PeerFinancialComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.dict(sys.modules, {"streamlit": types.ModuleType("streamlit")}):
            sys.path.insert(0, str(ROOT))
            try:
                cls.peer = importlib.import_module("peer_financial_comparison")
            finally:
                sys.path.pop(0)

    def test_four_ratios_and_percentage_point_differences(self):
        data = {
            "revenue_growth_rate": 53.43,
            "operating_margin": "-9.50%",
            "debt_ratio": 169.16,
            "current_ratio": 26.21,
        }
        other = {
            "revenue_growth_rate": 30,
            "operating_margin": "-5%",
            "debt_ratio": 100,
            "current_ratio": 50,
        }
        results = self.peer.compare_ratios(data, other)
        self.assertEqual(len(results), 4)
        self.assertEqual([r["difference_pp"] for r in results],
                         [23.43, -4.5, 69.16, -23.79])

    def test_no_invented_metrics_and_invalid_values_ignored(self):
        self.assertEqual(self.peer.compare_ratios(
            {"debt_ratio": None, "current_ratio": "NaN"},
            {"debt_ratio": 0, "current_ratio": 25}), [])
        self.assertIsNone(self.peer.percentage(True))
        self.assertIsNone(self.peer.percentage(float("inf")))
        self.assertIsNone(self.peer.percentage("not a number"))

    def test_comparison_page_parses_and_has_separate_collapsed_options(self):
        import ast
        source = (ROOT / "peer_financial_comparison.py").read_text(encoding="utf-8")
        ast.parse(source)
        self.assertIn('with st.container():', source)
        self.assertNotIn('render_bok_benchmark(financial_result, company_info, company_id)', source)
        self.assertIn('with st.expander("개별 경쟁사 Open DART 비교", expanded=False):', source)
        self.assertIn('with st.expander("수동 비교 입력하기', source)

    def test_panel_requires_same_industry_year_basis_and_source(self):
        source = (ROOT / "peer_financial_comparison.py").read_text(encoding="utf-8")
        self.assertIn("industry.strip() != peer_industry.strip()", source)
        self.assertIn("peer_year.strip() != current_year", source)
        self.assertIn("peer_basis != target_basis", source)
        self.assertIn("not peer_name.strip() or not source_url.strip()", source)
        self.assertIn("업종 전체 평균·업계 순위·신용평가 결과가 아닙니다", source)
        self.assertNotIn("get_supabase_client(", source)
        self.assertNotIn("supabase.table(", source)
        self.assertNotIn("db.table(", source)
        self.assertNotIn(".insert(", source)
        self.assertNotIn(".update(", source)
        analysis = (ROOT / "app_pages/analysis.py").read_text(encoding="utf-8")
        self.assertIn("render_peer_comparison(financial_result, company_info, company_id)", analysis)

if __name__ == "__main__":
    unittest.main()
