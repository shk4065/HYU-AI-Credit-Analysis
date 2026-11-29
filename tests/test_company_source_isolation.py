"""Regression tests: C must not send unrelated PDF text to Gemini."""
import hashlib
import unittest
from pathlib import Path

from analysis_modules.company_source import (
    document_names, company_source_text, source_fingerprint,
)


class CCompanySourceIsolationTests(unittest.TestCase):
    def setUp(self):
        self.documents = [
            {"file_name": "루닛_사업보고서.pdf",
             "text": "루닛의 의료 AI 소프트웨어", "document_type": "business_plan"},
            {"file_name": "제이브이엠_사업보고서.pdf",
             "text": "제이브이엠의 조제 자동화 시스템", "document_type": "financial_statement"},
            {"file_name": "무관한_회사.pdf",
             "text": "타사의 재무제표와 투자계획", "document_type": "ir"},
        ]

    def test_all_uploaded_documents_are_not_implicitly_concatenated(self):
        self.assertEqual(len(document_names(self.documents)), 3)
        self.assertEqual(company_source_text(self.documents, None), "")

    def test_explicit_document_only_reaches_c(self):
        text = company_source_text(self.documents, "루닛_사업보고서.pdf")
        self.assertIn("루닛의 의료 AI", text)
        self.assertNotIn("제이브이엠", text)
        self.assertNotIn("타사의 재무제표", text)

    def test_another_file_has_different_fingerprint(self):
        a = company_source_text(self.documents, "루닛_사업보고서.pdf")
        b = company_source_text(self.documents, "제이브이엠_사업보고서.pdf")
        self.assertNotEqual(
            source_fingerprint("루닛_사업보고서.pdf", a),
            source_fingerprint("제이브이엠_사업보고서.pdf", b),
        )
        self.assertEqual(
            source_fingerprint("루닛_사업보고서.pdf", a),
            source_fingerprint("루닛_사업보고서.pdf", a),
        )

    def test_duplicate_document_names_are_listed_once(self):
        documents = self.documents + [dict(self.documents[0])]
        self.assertEqual(len(document_names(documents)), 3)

    def test_invalid_and_unknown_documents_do_not_leak_into_model(self):
        documents = self.documents + [{"file_name": "새 파일.pdf", "text": ""}, None]
        self.assertEqual(company_source_text(documents, "찾을수없음.pdf"), "")
        self.assertEqual(company_source_text(documents, "새 파일.pdf"), "")

    def test_gemini_c_integration_wires_b_and_selected_source(self):
        ui = (Path(__file__).resolve().parents[1] / "app_pages" / "analysis.py").read_text(encoding="utf-8")
        self.assertIn("company_source_text(documents, c_source_file)", ui)
        self.assertIn("financial_context=financial_result", ui)
        self.assertIn('result["source_text_fingerprint"]', ui)
        self.assertIn("source_matches_b", ui)
        self.assertIn("disabled=not can_run_c", ui)
        self.assertNotIn('for doc in documents if doc.get("text", "").strip()', ui)


if __name__ == "__main__":
    unittest.main()
