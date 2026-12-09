"""Source-grounded 2025 Bank of Korea book fallback regression."""
import ast
import importlib
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from analysis_modules.bok_pdf_fallback import get_official_pdf_2025, source_rows, resolve_sector


class OfficialBookTests(unittest.TestCase):
    def test_all_128_source_tables_are_recorded(self):
        records = source_rows()
        self.assertEqual(len(records), 128)
        self.assertEqual(records["C264"]["pdf_page"], 137)
        self.assertEqual(records["C261,2"]["pdf_page"], 135)

    def test_samsung_dart_sector_264_is_direct_match(self):
        r = get_official_pdf_2025(2025, "264")
        self.assertEqual(r["sector_code"], "C264")
        self.assertEqual(r["level"], "세부 업종")
        self.assertEqual(r["book_page"], 269)
        actual = r["official"]
        self.assertEqual([actual[key]["value"] for key in (
            "revenue_growth_rate", "operating_margin", "debt_ratio", "current_ratio"
        )], [12.89, 9.41, 43.29, 142.23])

    def test_related_semiconductor_is_combined_group_not_single_industry(self):
        r = get_official_pdf_2025(2025, "2611")
        self.assertEqual(r["sector_code"], "C261,2")
        self.assertEqual(r["level"], "복합·상위 업종")
        self.assertEqual(r["official"]["revenue_growth_rate"]["value"], 16.11)

    def test_automotive_industry_and_grouped_parts(self):
        self.assertEqual(get_official_pdf_2025(2025, "30121")["sector_code"], "C301")
        r = get_official_pdf_2025(2025, "302")
        self.assertEqual(r["sector_code"], "C302-4")
        self.assertEqual(r["level"], "복합·상위 업종")

    def test_no_unverified_year_or_sector(self):
        self.assertIsNone(get_official_pdf_2025(2024, "264"))
        self.assertIsNone(get_official_pdf_2025(2026, "264"))
        self.assertIsNone(get_official_pdf_2025(2025, "bad"))
        self.assertIsNone(get_official_pdf_2025(2025, "99999"))

    def test_no_default_to_all_industries_and_ui_still_keeps_ecos(self):
        rows = source_rows()
        self.assertIn("ALL", rows)
        self.assertIsNone(resolve_sector("99999", rows))
        ui = (ROOT / "inline_benchmark_ui.py").read_text(encoding="utf-8")
        ast.parse(ui)
        self.assertIn("get_official_pdf_2025(year, code)", ui)
        self.assertIn("cached_industry_stats(ecos_key, year, code)", ui)
        self.assertIn('"source_type": "pdf"', ui)
        self.assertIn("snapshot.get(\"source_type\") == \"pdf\"", ui)
        self.assertIn("official_pdf_2025_v1", ui)


if __name__ == "__main__":
    unittest.main()
