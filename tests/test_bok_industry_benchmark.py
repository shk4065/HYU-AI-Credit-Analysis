"""Offline checks for verified official Bank of Korea industry averages."""
import importlib
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def official(metric, sector, value, *, code="503Y101", year="2025"):
    return {
        "TIME": year, "UNIT_NAME": "%", "STAT_CODE": code,
        "STAT_NAME": "기업경영분석 업종별 통계",
        "ITEM_NAME1": sector, "ITEM_NAME2": metric,
        "DATA_VALUE": str(value),
    }


class BokBenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT))
        try:
            cls.mod = importlib.import_module("analysis_modules.bok_industry_benchmark")
        finally:
            sys.path.pop(0)

    def test_ksic_parent_mapping_and_no_invented_code(self):
        self.assertEqual(self.mod.industry_groups("30121"), ["C301", "C30"])
        self.assertEqual(self.mod.industry_groups("2611"), ["C261", "C261,2", "C26"])
        self.assertTrue(self.mod.exact_sector_match(
            official("부채비율", "C261,2 반도체 및 전자부품", 50), "C261,2"
        ))
        self.assertEqual(self.mod.industry_groups("301"), ["C301", "C30"])
        self.assertEqual(self.mod.industry_groups("미확인"), [])
        self.assertFalse(self.mod.exact_sector_match(official("부채비율", "C301,2", 100), "C301"))
        self.assertFalse(self.mod.exact_sector_match(official("부채비율", "C3011", 100), "C301"))

    def test_actual_annual_percentage_values_and_pp_sign(self):
        rows = [
            official("매출액증가율", "C301 자동차용 엔진 및 자동차", 3.5),
            official("매출액영업이익률", "C301 자동차용 엔진 및 자동차", 8.2),
            official("부채비율", "C301 자동차용 엔진 및 자동차", 80),
            official("유동비율", "C301 자동차용 엔진 및 자동차", 145.5),
        ]
        stats = self.mod.parse_official_rows(rows, 2025, "30121")
        self.assertEqual(len(stats), 4)
        got = self.mod.compare_to_sector({
            "revenue_growth_rate": 6.23, "operating_margin": 7.95,
            "debt_ratio": 61.76, "current_ratio": 156.55,
        }, stats)
        self.assertEqual([x["difference_pp"] for x in got], [2.73, -0.25, -18.24, 11.05])
        self.assertTrue(all(x["sector_code"] == "C301" for x in got))

    def test_reject_wrong_year_units_and_ambiguous_metrics(self):
        rows = [
            official("매출액증가율", "C301", 3.5, year="2024"),
            dict(official("부채비율", "C301", 8.3), UNIT_NAME="배"),
            official("영업이익률", "C301", 1.5),
            official("부채비율", "C301", 80),
            official("부채비율", "C301", 85),
        ]
        self.assertEqual(self.mod.parse_official_rows(rows, 2025, "30121"), {})

    def test_broader_sector_is_labeled_and_no_false_exact(self):
        rows = [official("유동비율", "C30 자동차 및 트레일러", 142)]
        result = self.mod.parse_official_rows(rows, 2025, "30121")
        self.assertEqual(result["current_ratio"]["sector"], "C30")
        self.assertEqual(self.mod.parse_official_rows(rows, 2025, "2611"), {})

    def test_partial_official_series_is_not_invented(self):
        def fake(key, service, *args):
            self.assertEqual(service, "StatisticSearch")
            if args[2] == "503Y101":
                return {"row": [official("부채비율", "C301", 80)]}
            raise self.mod.EcosError("unavailable")
        stats = self.mod.fetch_ecos_sector_stats("example-key", 2025, "30121", requester=fake)
        self.assertEqual(list(stats), ["debt_ratio"])
        with self.assertRaises(self.mod.EcosError):
            self.mod.fetch_ecos_sector_stats("example-key", 2025, "2611", requester=fake)

    def test_ecos_601_is_explained_not_masked_as_bad_industry(self):
        def outage(key, service, *args):
            raise self.mod.EcosError("ECOS API 응답 ERROR-601.")
        with self.assertRaises(self.mod.EcosError) as ctx:
            self.mod.fetch_ecos_sector_stats("demo-key", 2025, "2611", requester=outage)
        self.assertIn("ERROR-601", str(ctx.exception))
        self.assertIn("한국은행", str(ctx.exception))

    def test_mismatched_but_successful_response_is_separate_error(self):
        def wrong_sector(key, service, *args):
            return {"row": [official("부채비율", "C301", 80)]}
        with self.assertRaises(self.mod.EcosError) as ctx:
            self.mod.fetch_ecos_sector_stats("demo-key", 2025, "2611",
                                             requester=wrong_sector)
        self.assertIn("업종", str(ctx.exception))
        self.assertNotIn("ERROR-601", str(ctx.exception))

    def test_ecos_diagnostics_only_show_safe_status_codes(self):
        text = self.mod.summarize_ecos_failure(
            ["INFO-200", "ERROR-601", "INFO-200", "통계표 조회 실패"], 0
        )
        self.assertIn("ERROR-601", text)
        self.assertIn("INFO-200", text)
        self.assertNotIn("통계표 조회 실패", text)
        missing = self.mod.summarize_ecos_failure(["INFO-200"], 0)
        self.assertIn("데이터를 받지 못했습니다", missing)
        mapped = self.mod.summarize_ecos_failure([], 15)
        self.assertIn("행은 수신했으나", mapped)
        self.assertIn("업종", mapped)

    def test_ui_requires_validated_dart_and_ecos_keys(self):
        ui = (ROOT / "bok_benchmark_ui.py").read_text(encoding="utf-8")
        self.assertIn("ECOS_API_KEY", ui)
        self.assertIn("DART_API_KEY", ui)
        self.assertIn("official_profile(dart_key", ui)
        self.assertIn("cached_industry_stats(ecos_key, year, industry_code)", ui)
        self.assertIn("st.session_state.pop(result_key, None)", ui)
        self.assertNotIn("get_supabase_client(", ui)
        self.assertNotIn(".insert(", ui)
        from ast import parse
        parse(ui)
        peer = (ROOT / "peer_financial_comparison.py").read_text(encoding="utf-8")
        analysis = (ROOT / "app_pages/analysis.py").read_text(encoding="utf-8")
        self.assertIn("render_financial_metrics_with_sector(financial_result, company_info, company_id)", analysis)
        self.assertNotIn("render_bok_benchmark(financial_result, company_info, company_id)", peer)
        inline = (ROOT / "inline_benchmark_ui.py").read_text(encoding="utf-8")
        self.assertIn("automatic_benchmark(result, info, company_id)", inline)
        self.assertIn('key=f"bok_auto_retry_{company_id}"', inline)
        from ast import parse as parse_source
        parse_source(inline)
        self.assertIn('with st.expander("수동 비교 입력하기', peer)


if __name__ == "__main__":
    unittest.main()
