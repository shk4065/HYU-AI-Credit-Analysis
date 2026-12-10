"""Offline source-backed listed-company search without live DART calls."""
import ast
import unittest
from pathlib import Path
from analysis_modules.dart_local_index import bundled_directory, search_bundled, AS_OF


class ListedDirectoryTests(unittest.TestCase):
    def test_offline_source_and_coverage(self):
        rows = bundled_directory()
        self.assertGreaterEqual(len(rows), 3900)
        self.assertEqual(AS_OF, "2026-12-07")
        for name, code in (("한빛레이저", "00607496"),("에스피소프트", "01381391"),
                           ("삼성전자", "00126380"),("SK하이닉스", "00164779")):
            found = search_bundled(name)
            self.assertTrue(any(v["corp_code"] == code and v["corp_name"] == name for v in found))
        self.assertTrue(all(set(r) == {"corp_code", "corp_name", "stock_code", "market"} for r in rows))

    def test_hl_mando_exact_alias_search_uses_verified_crosswalk(self):
        for name in ("hl만도", "HL만도", "에이치엘만도 주식회사"):
            rows = search_bundled(name)
            self.assertEqual([(r["corp_code"], r["stock_code"]) for r in rows], [("01042775", "204320")])

    def test_any_listed_ticker_is_searchable(self):
        for ticker, code in (("005930", "00126380"), ("204320", "01042775"), ("000660","00164779")):
            self.assertTrue(any(r["corp_code"] == code and r["stock_code"] == ticker for r in search_bundled(ticker)))

    def test_guest_start_requires_live_verification(self):
        src = Path("dart_entry_ui.py").read_text(encoding="utf-8")
        ast.parse(src)
        self.assertIn("local = search_bundled(query)", src)
        self.assertIn('st.session_state["guest_dart_local_unverified"] = True',src)
        self.assertIn("_prepare_guest_company(confirmed, profile, verified=True)",src)
        self.assertIn("_prepare_guest_company(selected, verified=False)",src)
        self.assertIn('st.session_state[f"dart_pending_corp_{new_scope}"]', src)
        self.assertIn('st.session_state[f"dart_local_unverified_{scope}"] = True',src)
        self.assertIn('profile = parse_company_overview(response, selected["corp_code"], selected["corp_name"]',src)
        self.assertIn('raw = _json("company.json", api_key, corp_code=pending["corp_code"])',src)
        self.assertNotIn("supabase.table(",src)


if __name__=="__main__":
    unittest.main()
