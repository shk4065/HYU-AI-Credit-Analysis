"""Offline verification of DART-original-first C source import."""
import io
import unittest
import zipfile
from datetime import date
from unittest.mock import patch

from analysis_modules.dart_api import DartError
from analysis_modules.dart_disclosure import (
    annual_filings, download_business_source, extract_business_section,
    business_body_filing, download_selected_business_source,
)


CORP = "01234567"
RECEIPT = "20260331001234"


def zip_content(text, name="2025_annual.xml"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(name, text.encode("utf-8"))
    return buf.getvalue()


class DisclosureTests(unittest.TestCase):
    def setUp(self):
        self.section = "II. 사업의 내용"
        self.body = (
            "가. 사업 개요. 당사는 공개 자료에서 기술 및 제품과 "
            "판매경로, 시장 경쟁 상황을 설명하는 사업내용을 제공합니다. "
        ) * 35
        self.report = (
            "<DOCUMENT><BODY>"
            "<TITLE>목차</TITLE><P>II. 사업의 내용</P><P>III. 재무에 관한 사항</P>"
            f"<TITLE>{self.section}</TITLE><P>{self.body}</P>"
            "<TITLE>III. 재무에 관한 사항</TITLE><P>재무제표 본문</P>"
            "</BODY></DOCUMENT>"
        )

    def test_annual_filings_choose_latest_amendment_with_year_and_corp(self):
        payload = {"status": "000", "list": [
            {"corp_code": CORP, "rcept_no": "20260330000001",
             "rcept_dt": "20260330", "report_nm": "사업보고서(2025.12)", "rm": ""},
            {"corp_code": CORP, "rcept_no": RECEIPT,
             "rcept_dt": "20260331", "report_nm": "[기재정정]사업보고서 (2025.12)", "rm": ""},
            {"corp_code": CORP, "rcept_no": "20260202000321",
             "rcept_dt": "20260202", "report_nm": "분기보고서(2025.09)", "rm": ""},
            {"corp_code": "99999999", "rcept_no": "20260331000321",
             "rcept_dt": "20260331", "report_nm": "사업보고서(2025.12)", "rm": ""},
        ]}
        with patch("analysis_modules.dart_disclosure._json", return_value=payload) as mock:
            filings = annual_filings("dummy", CORP, today=date(2026, 11, 30))
        self.assertEqual(len(filings), 2)
        self.assertEqual(filings[0]["rcept_no"], RECEIPT)
        self.assertEqual(filings[0]["year"], 2025)
        self.assertEqual(filings[0]["corp_code"], CORP)
        self.assertTrue(filings[0]["url"].endswith(RECEIPT))
        self.assertEqual(mock.call_args.args[:2], ("list.json", "dummy"))
        self.assertEqual(mock.call_args.kwargs["pblntf_detail_ty"], "A001")

    def test_zip_business_section_skips_toc_and_financial_content(self):
        text = extract_business_section(zip_content(self.report))
        self.assertIn("사업 개요", text)
        self.assertNotIn("재무제표 본문", text)
        self.assertNotIn("III. 재무에 관한 사항", text)
        self.assertGreater(len(text), 1000)

    def test_download_checks_corp_and_year_before_network(self):
        filing = {
            "corp_code": CORP, "rcept_no": RECEIPT,
            "year": 2025, "report_nm": "사업보고서(2025.12)",
        }
        with patch("analysis_modules.dart_disclosure._get", return_value=zip_content(self.report)) as request:
            with self.assertRaisesRegex(DartError, "기업번호"):
                download_business_source("dummy", "87654321", filing)
            with self.assertRaisesRegex(DartError, "연도"):
                download_business_source("dummy", CORP, filing, expected_year=2024)
            request.assert_not_called()
            source = download_business_source("dummy", CORP, filing, expected_year=2025)
        self.assertEqual(source["corp_code"], CORP)
        self.assertEqual(source["rcept_no"], RECEIPT)
        self.assertIn("DART 사업보고서", source["source_text"])
        self.assertIn("사업 개요", source["source_text"])

    def test_official_relay_supplies_list_and_original_zip_without_direct_calls(self):
        payload = {"status": "000", "list": [
            {"corp_code": CORP, "rcept_no": RECEIPT,
             "rcept_dt": "20260331", "report_nm": "사업보고서(2025.12)", "rm": ""},
        ]}
        archive = zip_content(self.report)
        with patch("analysis_modules.dart_disclosure.fetch_disclosure",
                   side_effect=[payload, archive]) as relay, patch(
                   "analysis_modules.dart_disclosure._get") as direct_doc, patch(
                   "analysis_modules.dart_disclosure._json") as direct_list:
            filings = annual_filings("dummy", CORP, today=date(2026, 11, 30))
            source = download_business_source("dummy", CORP, filings[0], expected_year=2025)
        direct_doc.assert_not_called()
        direct_list.assert_not_called()
        self.assertEqual(relay.call_args_list[0].kwargs["corp_code"], CORP)
        self.assertEqual(relay.call_args_list[1].kwargs["receipt"], RECEIPT)
        self.assertIn("사업 개요", source["source_text"])

    def test_relay_no_filings_does_not_requery_direct(self):
        with patch("analysis_modules.dart_disclosure.fetch_disclosure",
                   return_value={"status": "013"}), patch(
                   "analysis_modules.dart_disclosure._json") as direct:
            self.assertEqual(annual_filings("dummy", CORP), [])
        direct.assert_not_called()

    def test_missing_business_section_does_not_become_invented_context(self):
        bogus = zip_content("<DOCUMENT><BODY>목차만 있습니다.</BODY></DOCUMENT>")
        with self.assertRaisesRegex(DartError, "사업내용"):
            extract_business_section(bogus)

    def test_dart_error_xml_and_invalid_zip(self):
        with self.assertRaisesRegex(DartError, "파일이 존재하지"):
            extract_business_section(b"<result><status>014</status></result>")
        with self.assertRaisesRegex(DartError, "ZIP 파일"):
            extract_business_section(b"not a ZIP")

    def test_attachment_correction_selects_same_period_body(self):
        original = {"corp_code":"00962223", "year":2025, "report_nm":"사업보고서 (2025.12)",
                    "rcept_dt":"20260316","rcept_no":"20260316000916"}
        attachment = dict(original, report_nm="[첨부정정]사업보고서 (2025.12)",rcept_no="20260316001331")
        other_corp = dict(original,corp_code="99999999",rcept_no="20260316001200")
        other_period = dict(original,report_nm="사업보고서 (2025.06)",rcept_no="20260316001201")
        with patch("analysis_modules.dart_disclosure.fetch_disclosure", return_value=zip_content(self.report)) as relay:
            source = download_selected_business_source("dummy","00962223",attachment,
                [attachment,other_corp,other_period,original],expected_year=2025)
        relay.assert_called_once_with("document","dummy",receipt=original["rcept_no"])
        self.assertEqual(source["rcept_no"],original["rcept_no"])
        self.assertEqual(source["selected_rcept_no"],attachment["rcept_no"])
        self.assertIn("첨부정정 별도 확인",source["source_name"])
        self.assertIn("첨부정정 문서는 분석에 포함하지 않았습니다",source["source_text"])

    def test_never_skip_content_correction_or_cross_period(self):
        original={"corp_code":CORP,"year":2025,"report_nm":"사업보고서(2025.12)","rcept_dt":"20260301","rcept_no":"20260301000001"}
        body=dict(original,report_nm="[기재정정]사업보고서(2025.12)",rcept_dt="20260302",rcept_no="20260302000001")
        attachment=dict(original,report_nm="[첨부정정]사업보고서(2025.12)",rcept_dt="20260303",rcept_no="20260303000001")
        later=dict(original,rcept_dt="20260304",rcept_no="20260304000001")
        self.assertEqual(business_body_filing(attachment,[later,attachment,body,original],CORP,2025),body)
        self.assertEqual(business_body_filing(body,[original,body],CORP,2025),body)
        self.assertEqual(business_body_filing(attachment,[attachment,dict(original,year=2024)],CORP,2025),attachment)
        with patch("analysis_modules.dart_disclosure.fetch_disclosure",return_value=b"<result><status>014</status></result>") as relay:
            with self.assertRaisesRegex(DartError,"파일이 존재하지"):
                download_selected_business_source("dummy",CORP,attachment,[attachment,body,original],2025)
        relay.assert_called_once_with("document","dummy",receipt=body["rcept_no"])

    def test_archive_size_limit(self):
        with patch("analysis_modules.dart_disclosure.MAX_ARCHIVE_BYTES", 40):
            with self.assertRaisesRegex(DartError, "허용 범위"):
                extract_business_section(zip_content(self.report))


if __name__ == "__main__":
    unittest.main()
