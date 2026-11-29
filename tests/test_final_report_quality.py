"""Review draft provenance, stale AI opinions, and sensitive test-data warnings."""
import unittest
from pathlib import Path
from analysis_modules.report_quality import (
    financial_basis_note, employee_reference_note,
    stale_opinion_note, quality_warnings,
)

ROOT = Path(__file__).resolve().parents[1]


class ReportQualityAuditTests(unittest.TestCase):
    def test_financial_basis_from_saved_user_reviewed_company_result(self):
        note = financial_basis_note({
            "source": "user_reviewed_financial_values",
            "financial_years": [2023, 2024],
            "unit": "원",
        })
        self.assertIn("2023~2024년", note)
        self.assertIn("담당자가 입력·확인한 수치", note)
        self.assertIn("연결/별도", note)

    def test_missing_basis_does_not_fake_year_or_provenance(self):
        self.assertIn("기준 회계연도 미기록",
                      financial_basis_note({"unit": "원"}))
        self.assertIn("미기록", employee_reference_note({"employee_count": 317}))

    def test_staff_asof_date_only_when_stored_explicitly(self):
        self.assertIn("2024-12-31", employee_reference_note({
            "employee_count_reference_date": "2024-12-31"
        }))
        self.assertNotIn("2024-12-31", employee_reference_note({
            "employee_count": "317",
        }))

    def test_stale_opinion_has_provenance_warning_not_silent_regeneration(self):
        self.assertIn("현재", stale_opinion_note(True, False))
        self.assertEqual(stale_opinion_note(True, True), "")
        self.assertEqual(stale_opinion_note(False, False), "")

    def test_real_jvm_draft_produces_clear_manual_review_warnings(self):
        text = ("25년 상반기 양산 예정 신제품 기술 문서 확인.\n"
                "수주잔고 실사실제 증빙 확인")
        flags = quality_warnings(
            text, {"additional_notes": "ㅇㅇ"}, current_year=2026,
        )
        self.assertEqual(len(flags), 3)
        self.assertTrue(any("오탈자" in f for f in flags))
        self.assertTrue(any("테스트용" in f for f in flags))
        self.assertTrue(any("이행" in f for f in flags))

    def test_report_code_shows_warnings_and_preserves_download_editor(self):
        report = (ROOT / "app_pages" / "report.py").read_text(encoding="utf-8")
        self.assertIn("quality_warnings(report_text, inspection_result)", report)
        self.assertIn("financial_basis_note(financial_result)", report)
        self.assertIn("employee_reference_note(company_info)", report)
        self.assertIn("stale_opinion_note(has_opinion, cached_opinion)", report)
        self.assertIn("st.text_area(", report)
        self.assertIn("st.download_button(", report)
        self.assertIn("기업 검토보고서 초안", report)


if __name__ == "__main__":
    unittest.main()
