"""Offline Open DART adapter tests; no API key, network or database access."""
import unittest
import io
import zipfile
from unittest.mock import patch

from analysis_modules.dart_api import (
    DartError, _amount, search_corporations, make_draft, fetch_annual_draft, corporation_codes,
)

CODE = "01234567"


def row(account_id, name, prev, curr, **extra):
    return {"corp_code": CODE, "fs_div": "CFS", "sj_div": "BS",
            "account_id": account_id, "account_nm": name,
            "frmtrm_amount": prev, "thstrm_amount": curr, **extra}


class DartFinancialImportTests(unittest.TestCase):

    def test_exact_no_data_cfs_retries_same_company_year_ofs(self):
        from analysis_modules.dart_financial_basis import fetch_with_basis_fallback, NO_DATA
        from unittest.mock import Mock, call
        draft = {"corp_code":"00161860","current_year":2025,"previous_year":2024,"basis":"별도"}
        fetch = Mock(side_effect=[DartError(NO_DATA), draft])
        result, actual = fetch_with_basis_fallback("dummy","00161860",2025,"CFS",fetcher=fetch)
        self.assertEqual((result, actual),(draft,"OFS"))
        self.assertEqual(fetch.call_args_list,[call("dummy","00161860",2025,"CFS"),call("dummy","00161860",2025,"OFS")])

    def test_no_fallback_on_success_or_non_013_or_explicit_ofs(self):
        from analysis_modules.dart_financial_basis import fetch_with_basis_fallback, NO_DATA
        from unittest.mock import Mock
        draft = {"corp_code":CODE,"current_year":2025,"previous_year":2024,"basis":"연결"}
        fetch = Mock(return_value=draft)
        self.assertEqual(fetch_with_basis_fallback("dummy",CODE,2025,"CFS",fetcher=fetch),(draft,"CFS"))
        fetch.assert_called_once()
        for basis, message in (("CFS","DART 서버 연결 시간이 초과되었습니다."),("CFS","DART 인증키를 확인해 주세요."),("CFS","대상 계정의 전기·당기 금액이 없습니다."),("OFS",NO_DATA)):
            with self.subTest(basis=basis,message=message):
                fetch = Mock(side_effect=DartError(message))
                with self.assertRaises(DartError):
                    fetch_with_basis_fallback("dummy",CODE,2025,basis,fetcher=fetch)
                fetch.assert_called_once()

    def test_fallback_both_missing_or_mismatched_result_is_not_accepted(self):
        from analysis_modules.dart_financial_basis import fetch_with_basis_fallback, NO_DATA
        from unittest.mock import Mock
        fetch = Mock(side_effect=[DartError(NO_DATA),DartError(NO_DATA)])
        with self.assertRaisesRegex(DartError,"연결·별도"):
            fetch_with_basis_fallback("dummy",CODE,2025,"CFS",fetcher=fetch)
        self.assertEqual(fetch.call_count,2)
        for field,value in (("corp_code","99999999"),("current_year",2024),("basis","연결")):
            result={"corp_code":CODE,"current_year":2025,"previous_year":2024,"basis":"별도"}
            result[field]=value
            fetch=Mock(side_effect=[DartError(NO_DATA),result])
            with self.assertRaisesRegex(DartError,"기준이 일치하지"):
                fetch_with_basis_fallback("dummy",CODE,2025,"CFS",fetcher=fetch)

    def test_ui_switches_basis_before_radio_and_preserves_confirmation(self):
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]
        source=(root/"dart_entry_ui.py").read_text()
        self.assertLess(source.index('pending_switch = st.session_state.pop(switch_key'),source.index('basis = st.radio("재무제표 기준"'))
        self.assertIn('"year": year, "basis": actual_basis',source)
        self.assertIn('별도 기준임을 확인한 뒤 금액을 반영해 주세요.',source)
        self.assertIn('reload_fields(scope, draft)',source)
        fin=(root/"financial_entry_ui.py").read_text()
        self.assertIn('retrieved_dart.get("basis") == ("OFS"',fin)

    def test_corporation_list_larger_than_http_limit(self):
        # ZIP is small, its uncompressed XML deliberately exceeds the fake
        # 250-byte HTTP limit. This previously failed before any search.
        xml = ('<?xml version="1.0" encoding="UTF-8"?>'
               '<result><list><corp_code>01234567</corp_code><corp_name>루닛</corp_name>'
               '<stock_code>328130</stock_code></list>' + (' ' * 2048) +
               '<list><corp_code>12345678</corp_code><corp_name>제이브이엠</corp_name>'
               '<stock_code>054950</stock_code></list></result>').encode("utf-8")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("CORPCODE.xml", xml)
        with patch("analysis_modules.dart_api._get", return_value=buf.getvalue()):
            with patch("analysis_modules.dart_api.MAX_BYTES", 250):
                rows = corporation_codes("dummy")
        self.assertEqual([r["corp_name"] for r in rows], ["루닛", "제이브이엠"])

    def test_dart_xml_error_gives_safe_message(self):
        with patch("analysis_modules.dart_api._get", return_value=b"<result><status>010</status></result>"):
            with self.assertRaisesRegex(DartError, "인증키"):
                corporation_codes("dummy")

    def test_dart_api_errors_are_not_disguised_as_invalid_json(self):
        from analysis_modules.dart_api import _json
        with patch("analysis_modules.dart_api._get",
                   side_effect=DartError("DART 서버 연결 시간이 초과되었습니다.")):
            with self.assertRaisesRegex(DartError, "시간이 초과") as caught:
                _json("company.json", "dummy", corp_code="00126380")
            self.assertNotIn("JSON", str(caught.exception))
        with patch("analysis_modules.dart_api._get", return_value=b"<not-json>"):
            with self.assertRaisesRegex(DartError, "JSON 형식"):
                _json("company.json", "dummy", corp_code="00126380")

    def test_dart_tls_12_cipher_compatibility_and_cert_verification(self):
        import ssl
        from analysis_modules.dart_api import _dart_tls_context
        ctx = _dart_tls_context()
        self.assertEqual(ctx.minimum_version, ssl.TLSVersion.TLSv1_2)
        self.assertEqual(ctx.maximum_version, ssl.TLSVersion.TLSv1_2)
        self.assertEqual(ctx.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(ctx.check_hostname)
        self.assertTrue(any(c["name"] == "AES128-GCM-SHA256" for c in ctx.get_ciphers()))

    def test_all_official_dart_requests_use_verified_tls_context(self):
        from analysis_modules.dart_api import _get
        from unittest.mock import MagicMock
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b'{"status":"000"}'
        with patch("analysis_modules.dart_api.urllib.request.urlopen",
                   return_value=response) as opening:
            self.assertEqual(_get("company.json", "dummy", corp_code="00126380"), b'{"status":"000"}')
            self.assertEqual(opening.call_count, 1)
            self.assertTrue(opening.call_args.kwargs["context"].check_hostname)
            self.assertEqual(opening.call_args.kwargs["context"].maximum_version,
                             __import__("ssl").TLSVersion.TLSv1_2)

    def test_relay_first_preserves_official_json_and_avoids_direct_timeout(self):
        from analysis_modules.dart_api import _get
        with patch("analysis_modules.dart_relay_transport.fetch_official_dart_via_supabase",
                   return_value=b'{"status":"000","corp_code":"00126380"}') as relay:
            with patch("analysis_modules.dart_api.urllib.request.urlopen") as direct:
                result = _get("company.json", "0" * 40, corp_code="00126380")
                self.assertIn(b'"status":"000"', result)
                relay.assert_called_once()
                direct.assert_not_called()

    def test_relay_error_falls_back_to_existing_direct_dart(self):
        from analysis_modules.dart_api import _get
        with patch("analysis_modules.dart_relay_transport.fetch_official_dart_via_supabase",
                   return_value=None):
            with patch("analysis_modules.dart_api.urllib.request.urlopen") as direct:
                direct.return_value.__enter__.return_value.read.return_value = b'{"status":"000"}'
                self.assertEqual(_get("company.json", "0"*40, corp_code="00126380"),
                                 b'{"status":"000"}')

    def test_company_overview_http_timeout_is_bounded(self):
        import urllib.error
        from analysis_modules.dart_api import _get
        with patch("analysis_modules.dart_api.urllib.request.urlopen",
                   side_effect=urllib.error.URLError(TimeoutError("timed out"))) as opening:
            with self.assertRaisesRegex(DartError, "시간이 초과"):
                _get("company.json", "dummy", corp_code="00126380")
            self.assertEqual(opening.call_count, 1)
            self.assertEqual(opening.call_args.kwargs["timeout"], 9)

    def test_bulk_corporation_list_timeout_is_single_bounded_attempt(self):
        import urllib.error
        from analysis_modules.dart_api import _get
        with patch("analysis_modules.dart_api.urllib.request.urlopen",
                   side_effect=urllib.error.URLError(TimeoutError("timed out"))) as opening:
            with self.assertRaisesRegex(DartError, "시간이 초과"):
                _get("corpCode.xml", "dummy")
            self.assertEqual(opening.call_count, 1)
            self.assertEqual(opening.call_args.kwargs["timeout"], 11)

    def test_company_search_exact_first(self):
        choices = [{"corp_name": "루닛헬스", "corp_code": "11111111", "stock_code": ""},
                   {"corp_name": "루닛", "corp_code": CODE, "stock_code": "328130"}]
        self.assertEqual(search_corporations(choices, "루닛")[0]["corp_code"], CODE)
        self.assertEqual(search_corporations(choices, "가"), [])

    def test_numeric_formats(self):
        self.assertEqual(_amount("(1,200)"), -1200)
        self.assertEqual(_amount("1,000"), 1000)
        self.assertIsNone(_amount("-"))
        self.assertIsNone(_amount("정보없음"))

    def test_two_year_and_basis(self):
        obj = {"status": "000", "list": [
            row("ifrs-full_Revenue", "매출액", "100", "120", sj_div="IS"),
            row("dart_OperatingIncomeLoss", "영업이익(손실)", "-10", "6", sj_div="IS"),
            row("ifrs-full_Liabilities", "부채총계", "200", "300"),
            row("ifrs-full_Equity", "자본총계", "250", "260"),
            row("ifrs-full_CurrentAssets", "유동자산", "80", "90"),
            row("ifrs-full_CurrentLiabilities", "유동부채", "40", "50"),
            row("ifrs-full_Revenue", "매출액", "999", "999", fs_div="OFS", sj_div="IS"),
            row("ifrs-full_Revenue", "매출액", "888", "888", corp_code="99999999", sj_div="IS"),
        ]}
        draft = make_draft(obj, 2025, "CFS", CODE)
        self.assertEqual((draft["previous_year"], draft["current_year"]), (2024, 2025))
        self.assertEqual(draft["unit"], "원")
        self.assertEqual(draft["values"]["revenue"]["current"], "120")
        self.assertEqual(draft["values"]["operating_profit"]["previous"], "-10")
        self.assertEqual(len(draft["values"]), 6)

    def test_conflicting_account_is_not_auto_imported(self):
        obj = {"status": "000", "list": [
            row("ifrs-full_Revenue", "매출액", "100", "120", sj_div="IS"),
            row("ifrs-full_Revenue", "매출액", "100", "121", sj_div="IS"),
            row("ifrs-full_Equity", "자본총계", "250", "260")
        ]}
        draft = make_draft(obj, 2025, "CFS", CODE)
        self.assertNotIn("revenue", draft["values"])
        self.assertEqual(draft["values"]["total_equity"]["current"], "260")

    def test_current_totals_prefer_standard_id_and_exact_alias(self):
        draft = make_draft({"status": "000", "list": [
            row("ifrs-full_CurrentAssets", "유동자산", "400", "500"),
            row("custom_CurrentAssets", "유동자산", "99", "98"),
            row("custom_CurrentLiabilities", "유동부채합계", "200", "250"),
            row("ifrs-full_NoncurrentLiabilities", "유동부채", "123", "124"),
        ]}, 2025, "CFS", CODE)
        self.assertEqual(draft["values"]["current_assets"], {"previous": "400", "current": "500"})
        self.assertEqual(draft["values"]["current_liabilities"]["current"], "250")

    def test_current_conflicts_are_resolved_only_by_exact_balance_identity(self):
        rows = [
            row("ifrs-full_CurrentAssets", "유동자산", "400", "500"),
            row("ifrs-full_CurrentAssets", "유동자산", "401", "501"),
            row("ifrs-full_Assets", "자산총계", "900", "1000"),
            row("ifrs-full_NoncurrentAssets", "비유동자산", "500", "500"),
            row("ifrs-full_Liabilities", "부채총계", "300", "400"),
            row("ifrs-full_NoncurrentLiabilities", "비유동부채", "100", "150"),
        ]
        draft = make_draft({"status": "000", "list": rows}, 2025, "CFS", CODE)
        self.assertEqual(draft["values"]["current_assets"]["current"], "500")
        self.assertEqual(draft["values"]["current_liabilities"]["current"], "250")
        self.assertIn("차감 계산", draft["sources"]["current_liabilities"]["page"])
        self.assertEqual(draft["diagnostic"]["derived_fields"], ["current_liabilities"])
        self.assertIn("유동부채", " ".join(draft["warnings"]))
        self.assertNotIn("current_liabilities", " ".join(draft["warnings"]))
        rows[2]["thstrm_amount"] = "1003"
        rejected = make_draft({"status": "000", "list": rows}, 2025, "CFS", CODE)
        self.assertNotIn("current_assets", rejected["values"])
        self.assertIn("current_assets", rejected["diagnostic"]["ambiguous_fields"])

    def test_current_totals_do_not_mix_filings_or_bases(self):
        rows = [
            row("ifrs-full_Assets", "자산총계", "900", "1000", rcept_no="20260301000001"),
            row("ifrs-full_NoncurrentAssets", "비유동자산", "500", "500", rcept_no="20260301000002"),
            row("ifrs-full_Liabilities", "부채총계", "300", "400"),
            row("ifrs-full_NoncurrentLiabilities", "비유동부채", "100", "150", fs_div="OFS"),
            row("ifrs-full_Equity", "자본총계", "600", "600"),
        ]
        draft = make_draft({"status": "000", "list": rows}, 2025, "CFS", CODE)
        self.assertNotIn("current_assets", draft["values"])
        self.assertNotIn("current_liabilities", draft["values"])

    def test_numeric_zero_is_not_missing(self):
        self.assertEqual(_amount(0), 0)

    def test_missing_and_other_company_not_accepted(self):
        with self.assertRaises(DartError):
            make_draft({"status": "000", "list": [
                row("ifrs-full_Revenue", "매출액", "100", "120", corp_code="99999999", sj_div="IS")
            ]}, 2025, "CFS", CODE)
        with self.assertRaises(DartError):
            fetch_annual_draft("dummy", "invalid", 2025)



    def test_real_dart_response_can_omit_fs_div(self):
        # Official fnlttSinglAcntAll response schema does not list fs_div on
        # individual rows: the request parameter already selected the basis.
        payload = {"status": "000", "list": [
            {k: v for k, v in row("ifrs-full_Equity", "자본총계", "400", "500").items()
             if k != "fs_div"},
            {k: v for k, v in row("ifrs-full_Revenue", "매출액", "100", "200", sj_div="IS").items()
             if k != "fs_div"},
        ]}
        for basis in ("CFS", "OFS"):
            draft = make_draft(payload, 2025, basis, CODE)
            self.assertEqual(draft["values"]["total_equity"]["current"], "500")
            self.assertEqual(draft["values"]["revenue"]["current"], "200")
            self.assertEqual(draft["diagnostic"]["basis_omitted_rows"], 2)

    def test_explicitly_wrong_basis_still_rejected(self):
        payload = {"status": "000", "list": [
            row("ifrs-full_Equity", "자본총계", "400", "500", fs_div="CFS"),
        ]}
        with self.assertRaisesRegex(DartError, "연결\\(CFS\\)"):
            make_draft(payload, 2025, "OFS", CODE)

    def test_alternative_dart_revenue_and_exact_korean_account_names(self):
        payload = {"status": "000", "list": [
            row("ifrs-full_RevenueFromContractsWithCustomers", "고객과의 계약에서 생기는 수익", "100", "150", sj_div="IS"),
            row("custom_Equity", "자 본 총 계", "350", "450"),
            row("custom_CurrentAssets", "유동자산", "400", "500"),
        ]}
        draft = make_draft(payload, 2025, "CFS", CODE)
        self.assertEqual(draft["values"]["revenue"]["current"], "150")
        self.assertEqual(draft["values"]["total_equity"]["previous"], "350")
        self.assertEqual(draft["diagnostic"]["recognized_accounts"], 3)

    def test_missing_statement_basis_reports_actionable_message(self):
        payload = {"status": "000", "list": [
            row("ifrs-full_Equity", "자본총계", "350", "450", fs_div="OFS"),
        ]}
        with self.assertRaisesRegex(DartError, "별도\\(OFS\\)"):
            make_draft(payload, 2025, "CFS", CODE)

    def test_no_api_rows_distinguished_from_unrecognized_accounts(self):
        with self.assertRaisesRegex(DartError, "금액 행"):
            make_draft({"status": "000", "list": []}, 2025, "CFS", CODE)
        with self.assertRaisesRegex(DartError, "계정명"):
            make_draft({"status": "000", "list": [
                row("custom_id", "기타포괄손익누계액", "350", "450"),
            ]}, 2025, "CFS", CODE)

    def test_endpoint_params_without_network(self):
        with patch("analysis_modules.dart_api._json", return_value={"status": "000", "list": [
            row("ifrs-full_Equity", "자본총계", "250", "260")
        ]}) as fake:
            result = fetch_annual_draft("dummy", CODE, 2025)
            self.assertEqual(result["values"]["total_equity"]["previous"], "250")
            fake.assert_called_once_with("fnlttSinglAcntAll.json", "dummy",
                                         corp_code=CODE, bsns_year="2025",
                                         reprt_code="11011", fs_div="CFS")


if __name__ == "__main__":
    unittest.main()
