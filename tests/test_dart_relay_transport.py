"""Restricted DART relay must avoid arbitrary endpoints and credential exposure."""
import ast
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch
from analysis_modules.dart_relay_transport import fetch_official_dart_via_supabase


class DartRelaySafetyTests(TestCase):
    def test_only_supported_dart_endpoints_with_official_ids(self):
        self.assertIsNone(fetch_official_dart_via_supabase("document.xml","0"*40,{"corp_code":"00126380"}))
        self.assertIsNone(fetch_official_dart_via_supabase("company.json","0"*40,{"corp_code":"../admin"}))
        self.assertIsNone(fetch_official_dart_via_supabase("company.json","short",{"corp_code":"00126380"}))
        self.assertIsNone(fetch_official_dart_via_supabase("fnlttSinglAcntAll.json","0"*40,{"corp_code":"00126380","bsns_year":"2025","reprt_code":"11011","fs_div":"BAD"}))

    def test_key_is_only_in_request_header_not_url_or_body(self):
        source=(Path(__file__).resolve().parents[1]/"analysis_modules/dart_relay_transport.py").read_text(encoding="utf-8")
        ast.parse(source)
        self.assertIn('"x-dart-key": api_key',source)
        self.assertIn('if not re.fullmatch(r"https://',source)
        self.assertIn('if document.get("status") == "000":',source)
        self.assertNotIn('print(api_key)',source)
        self.assertNotIn('f"?crtfc_key=',source)


if __name__=="__main__":
    main()
