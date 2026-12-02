"""Read actual multi-format uploads, never confuse formats with verified finance."""
import io
import unittest
from pathlib import Path

from analysis_modules.document_ingest import (
    extract_document_text, DocumentReadError, SUPPORTED_EXTENSIONS,
)


class MultiFormatDocumentUploadTests(unittest.TestCase):
    def test_txt_korean_utf8_bom(self):
        raw = "삼성전자\\n재무상태표\\n업종: 전자 제조업".replace("\\n", "\n").encode("utf-8-sig")
        self.assertIn("재무상태표", extract_document_text(raw, "company.txt"))

    def test_txt_korean_cp949(self):
        raw = "사업계획서: 한국어 문자".encode("cp949")
        self.assertIn("한국어", extract_document_text(raw, "사업계획.txt"))

    def test_docx_paragraph_and_table(self):
        from docx import Document
        doc = Document()
        doc.add_paragraph("삼성전자 기업 사업보고서")
        table = doc.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "매출액"
        table.cell(0, 1).text = "100억 원"
        out = io.BytesIO()
        doc.save(out)
        text = extract_document_text(out.getvalue(), "sample.docx")
        self.assertIn("삼성전자", text)
        self.assertIn("매출액", text)
        self.assertIn("100억 원", text)

    def test_hwpx_generated_by_our_report_exporter(self):
        from analysis_modules.report_exporter import generate_hwpx_bytes
        raw = generate_hwpx_bytes("기업 사업분석\n설립일: 1969-01-13", "삼성전자")
        text = extract_document_text(raw, "export.hwpx")
        self.assertIn("삼성전자", text)
        self.assertIn("사업분석", text)
        self.assertIn("1969-01-13", text)

    def test_pdf_with_selectable_text(self):
        import fitz
        pdf = fitz.open()
        page = pdf.new_page()
        page.insert_text((40, 40), "sample financial document")
        text = extract_document_text(pdf.tobytes(), "sample.pdf")
        self.assertIn("financial document", text)

    def test_invalid_archives_and_empty_documents(self):
        with self.assertRaises(DocumentReadError):
            extract_document_text(b"not docx", "bad.docx")
        with self.assertRaises(DocumentReadError):
            extract_document_text(b"not hwpx", "bad.hwpx")
        with self.assertRaises(DocumentReadError):
            extract_document_text(b"", "empty.txt")
        with self.assertRaises(DocumentReadError):
            extract_document_text(b"hello", "bad.hwp")
        with self.assertRaises(DocumentReadError):
            extract_document_text(b"hello", "bad.doc")

    def test_all_four_extensions(self):
        self.assertEqual(set(SUPPORTED_EXTENSIONS), {".pdf", ".docx", ".hwpx", ".txt"})

    def test_ui_routes_nonpdf_away_from_pdf_financial_geometry(self):
        source = (Path(__file__).resolve().parents[1] / "app_pages" / "upload.py").read_text()
        self.assertIn('type=["pdf", "docx", "hwpx", "txt"]', source)
        self.assertIn('if Path(uploaded_file.name).suffix.lower() == ".pdf":', source)
        self.assertIn('extract_document_text(uploaded_file.getvalue(), uploaded_file.name)', source)
        self.assertIn('pdf_uploaded_files =', source)
        self.assertIn('for index, uploaded in enumerate(pdf_uploaded_files):', source)


if __name__ == "__main__":
    unittest.main()
