"""Regression checks for 2023/2024 JVM employee counts from three uploaded PDFs."""
import unittest
from pathlib import Path

from analysis_modules.employee_latest import employee_reference_date, choose_latest_employee


def annual_report(filed, employee_year, employee_count, company="제이브이엠"):
    text = f"""사업보고서 제이브이엠
제출일 : {filed}
VIII. 임원 및 직원 등에 관한 사항
4. 직원 등 현황
(기준일 : {employee_year}년 12월 31일)
사업부문 성별 직원수 평균 근속연수 급여액
합계 {employee_count - 10} - 10 - {employee_count} 9.9 18,146 57
"""
    return {"file_name": f"[{company}]사업보고서({filed}).pdf", "text": text}


def profile(n):
    return {"company_name": "제이브이엠", "employee_count": str(n)}


class LatestEmployeeReportTests(unittest.TestCase):
    def setUp(self):
        self.old = annual_report("2024.03.21", 2023, 320)
        self.new = annual_report("2025.03.21", 2024, 317)
        self.audit = {
            "file_name": "[제이브이엠]감사보고서(2026.03.25).pdf",
            "text": "연결재무제표에 대한 감사보고서\n2025년 12월 31일 현재",
        }

    def test_actual_jvm_three_pdf_case_chooses_2024_staff_317(self):
        docs = [(self.old, profile(320)),
                (self.new, profile(317)),
                (self.audit, profile(""))]
        result = choose_latest_employee(docs)
        self.assertEqual(result["status"], "selected")
        self.assertEqual(result["count"], "317")
        self.assertEqual(result["reference_date"], "2024-12-31")
        self.assertEqual(result["source_file"], self.new["file_name"])

    def test_upload_order_and_filename_priority_do_not_override_year(self):
        docs = [(self.audit, profile("")),
                (self.new, profile(317)),
                (self.old, profile(320))]
        self.assertEqual(choose_latest_employee(docs)["count"], "317")

    def test_staff_year_comes_from_staff_section_not_filing_year(self):
        self.assertEqual(employee_reference_date(self.old["text"]), "2023-12-31")
        self.assertEqual(employee_reference_date(self.new["text"]), "2024-12-31")
        self.assertIsNone(employee_reference_date(self.audit["text"]))

    def test_newest_staff_table_unreadable_blocks_stale_older_count(self):
        broken = dict(self.new, text=self.new["text"].replace(
            "합계 307 - 10 - 317 9.9 18,146 57",
            "합계 307 - 10 - [읽을 수 없음] 9.9 18,146 57",
        ))
        selected = choose_latest_employee([
            (self.old, profile(320)), (broken, profile(""))
        ])
        self.assertEqual(selected["status"], "ambiguous")
        self.assertIsNone(selected["count"])
        self.assertEqual(selected["reference_date"], "2024-12-31")

    def test_conflict_on_same_reference_date_must_be_reviewed(self):
        same_year = annual_report("2025.04.15", 2024, 318)
        result = choose_latest_employee([
            (self.new, profile(317)), (same_year, profile(318))
        ])
        self.assertEqual(result["status"], "ambiguous")
        self.assertIsNone(result["count"])

    def test_undated_single_count_is_provisional(self):
        doc = {"file_name": "undated.pdf", "text": "직원 수 11명"}
        result = choose_latest_employee([(doc, profile(11))])
        self.assertEqual(result["count"], "11")
        self.assertEqual(result["status"], "selected_undated")

    def test_undated_conflicting_counts_not_automatically_selected(self):
        one = {"file_name": "first.pdf", "text": "직원 수 11명"}
        two = {"file_name": "second.pdf", "text": "직원 수 12명"}
        result = choose_latest_employee([(one, profile(11)), (two, profile(12))])
        self.assertEqual(result["status"], "ambiguous")
        self.assertIsNone(result["count"])

    def test_dated_staff_table_overrides_bad_profile_regex_candidate(self):
        # The true DART employee table is authoritative for this field.
        result = choose_latest_employee([(self.new, profile(1000))])
        self.assertEqual(result["count"], "317")

    def test_ui_uses_date_based_choice_not_first_employee_count(self):
        code = (Path(__file__).resolve().parents[1] / "app_pages" / "upload.py").read_text(encoding="utf-8")
        self.assertIn("choose_latest_employee(profiles)", code)
        self.assertIn('if key != "employee_count"', code)
        self.assertIn("직원 수:", code)
        self.assertIn("st.session_state[key] = value", code)


if __name__ == "__main__":
    unittest.main()
