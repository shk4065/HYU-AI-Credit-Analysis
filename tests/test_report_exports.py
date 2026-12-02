"""Regression tests for Streamlit Cloud Korean report exports."""
import io
import unittest
import zipfile

from analysis_modules.report_exporter import (
    generate_docx_bytes, generate_pdf_bytes, generate_hwpx_bytes,
)

SAMPLE = (
    "AI 기업진단 지원 서비스\n"
    "기업 검토보고서 초안\n\n"
    "작성일: 2026-12-02\n기업명: 삼성전자\n\n"
    "1. 기업 기본정보\n업종: 분석 자료 없음\n"
    "2. 재무 분석 결과\n매출액 증가율: 분석 자료 없음\n"
    "3. 기업 사업 분석\n"
    "※ 원본 자료와 대조가 필요합니다.\n"
    "긴 문장 검증: " + "연결재무제표" * 120 + "\n"
    "4. 현장실사 준비 및 결과\n미입력\n"
    "5. 종합 검토 의견\n담당자의 확인이 필요합니다.\n"
)


class ReportExports(unittest.TestCase):
    def test_word_package(self):
        from docx import Document
        result = generate_docx_bytes(SAMPLE, "삼성전자")
        doc = Document(io.BytesIO(result))
        self.assertIn("삼성전자", "\n".join(p.text for p in doc.paragraphs))

    def test_pdf_handles_many_korean_lines_and_long_unbroken_text(self):
        result = generate_pdf_bytes(SAMPLE, "삼성전자")
        self.assertTrue(result.startswith(b"%PDF-"))
        self.assertGreater(len(result), 3000)

    def test_hwpx_is_complete_and_reopenable(self):
        from hwpx import HwpxDocument
        data = generate_hwpx_bytes(SAMPLE, "삼성전자")
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(archive.read("mimetype"), b"application/hwp+zip")
            self.assertIn("META-INF/container.xml", archive.namelist())
        reopened = HwpxDocument.open(io.BytesIO(data))
        self.assertIn("삼성전자", reopened.text.plain())
        self.assertIn("담당자의 확인이 필요합니다", reopened.text.plain())


if __name__ == "__main__":
    unittest.main()
