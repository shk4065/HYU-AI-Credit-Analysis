"""Single PDF -> existing company form suggestions, without storing or mixing PDFs."""
import unittest
from pathlib import Path

from analysis_modules.company_pdf_profile import (
    company_identity_matches,
    extract_pdf_profile_suggestions,
    safe_apply_pdf_suggestions,
)
from analysis_modules.company_profile_edit import prepare_company_profile_patch

ROOT = Path(__file__).resolve().parents[1]

JVM_2024_REPORT = """
전자공시시스템 DART
회 사 명 : (주)제이브이엠
사업보고서 (2025.03.21)
VIII. 임원 및 직원 등에 관한 사항
4. 직원 등 현황
(기준일 : 2024년 12월 31일)
(단위 : 백만원)
직원수
기간의 정함이 없는 근로자   기간제 근로자
평균 근속연수
병원/약국자동화 남 274 - 10 - 284 9.5 16,642 59
병원/약국자동화 여 33 - - - 33 12.8 1,504 46
합계 307 - 10 - 317 9.9 18,146 57
5. 직원의 육아휴직 등 현황
"""

JVM_2023_REPORT = JVM_2024_REPORT.replace(
    "2024년 12월 31일", "2023년 12월 31일"
).replace(
    "합계 307 - 10 - 317 9.9", "합계 293 - 27 - 320 8.8"
).replace("2025.03.21", "2024.03.21")

JVM_REAL_FITZ_LINEWISE = """목                 차
회      사      명 :
(주)제이브이엠
전자공시시스템 dart.fss.or.kr
4. 직원 등 현황
5. 직원의 육아휴직 등 현황
(1) 육아지원제도 사용 현황
(기준일 : 2024년 12월 31일)
선임
전강진
(기준일 :
2024년 12월 31일
)
(단위 : 백만원)
직원
소속 외
근로자
비고
사업부문
성별
직 원 수
평 균
근속연수
연간급여
총 액
1인평균
급여액
남
여
계
기간의 정함이
없는 근로자
기간제
근로자
합 계
전체
(단시간
근로자)
전체
(단시간
근로자)
병원/약국자동화
남
274
-
10
-
284
9.5
16,642
59
병원/약국자동화
여
33
-
-
-
33
12.8
1,504
46
합 계
307
-
10
-
317
9.9
18,146
57
-
구분
당기(제29기)
전기(제28기)
"""
JVM_REAL_FITZ_LINEWISE_2023 = JVM_REAL_FITZ_LINEWISE.replace(
    "2024년 12월 31일", "2023년 12월 31일"
).replace(
    "307\n-\n10\n-\n317\n9.9", "293\n-\n27\n-\n320\n8.8"
)

LUNIT_REPORT = JVM_2024_REPORT.replace("(주)제이브이엠", "주식회사 루닛")


class SinglePdfProfileTests(unittest.TestCase):
    def setUp(self):
        self.base = {
            "company_name": "(주)제이브이엠",
            "industry": "병원·약국 자동화 시스템",
            "establishment_date": "1996년 7월 1일",
            "employee_count": "320",
            "business_registration_number": None,
            "industry_code": "C29192",
            "industry_name": "용기세척, 포장 및 충전기 제조업",
        }

    def test_exact_jvm_2024_staff_count_from_one_pdf(self):
        candidate = extract_pdf_profile_suggestions(
            JVM_2024_REPORT,
            "[제이브이엠]사업보고서(2025.03.21).pdf",
            self.base["company_name"],
        )
        self.assertEqual(candidate["status"], "found")
        self.assertEqual(candidate["fields"]["employee_count"], "317")
        self.assertEqual(candidate["staff_reference_date"], "2024-12-31")
        proposal = safe_apply_pdf_suggestions(self.base, candidate)
        self.assertEqual(proposal, {"employee_count": "317"})
        submitted = dict(self.base, **proposal)
        self.assertEqual(
            prepare_company_profile_patch(self.base, submitted),
            {"employee_count": "317"},
        )

    def test_actual_pymupdf_one_cell_per_line_staff_total(self):
        # Captured layout from user's 2025-03-21 JVM annual report:
        # headings can precede the staff table, and values are multiline.
        candidate = extract_pdf_profile_suggestions(
            JVM_REAL_FITZ_LINEWISE,
            "[제이브이엠]사업보고서(2025.03.21)(1).pdf",
            "(주)제이브이엠",
        )
        self.assertEqual(candidate["status"], "found")
        self.assertEqual(candidate["fields"]["employee_count"], "317")
        self.assertEqual(candidate["staff_reference_date"], "2024-12-31")

    def test_actual_pymupdf_2023_and_2024_three_pdfs_choose_latest(self):
        from analysis_modules.employee_latest import choose_latest_employee
        docs = [
            ({"file_name": "[제이브이엠]사업보고서(2024.03.21).pdf",
              "text": JVM_REAL_FITZ_LINEWISE_2023}, {"employee_count": ""}),
            ({"file_name": "[제이브이엠]사업보고서(2025.03.21).pdf",
              "text": JVM_REAL_FITZ_LINEWISE}, {"employee_count": ""}),
            ({"file_name": "감사보고서(2026.03.25).pdf",
              "text": "연결재무제표 감사보고서"}, {"employee_count": ""}),
        ]
        selected = choose_latest_employee(docs)
        self.assertEqual(selected["status"], "selected")
        self.assertEqual(selected["count"], "317")
        self.assertEqual(selected["reference_date"], "2024-12-31")

    def test_old_jvm_2023_pdf_is_dated_not_guessed_2024(self):
        c = extract_pdf_profile_suggestions(
            JVM_2023_REPORT, "[제이브이엠]사업보고서(2024.03.21).pdf",
            "(주)제이브이엠"
        )
        self.assertEqual(c["fields"]["employee_count"], "320")
        self.assertEqual(c["staff_reference_date"], "2023-12-31")

    def test_wrong_company_pdf_must_never_override_jvm_profile(self):
        c = extract_pdf_profile_suggestions(
            LUNIT_REPORT, "[루닛]사업보고서(2026.03.23).pdf", "(주)제이브이엠"
        )
        self.assertEqual(c["status"], "wrong_company")
        self.assertEqual(safe_apply_pdf_suggestions(self.base, c), {})

    def test_document_cover_overrides_misleading_filename(self):
        c = extract_pdf_profile_suggestions(
            LUNIT_REPORT, "[제이브이엠]사업보고서.pdf", "(주)제이브이엠"
        )
        self.assertEqual(c["status"], "wrong_company")

    def test_filename_match_allows_report_with_no_cover(self):
        c = extract_pdf_profile_suggestions(
            JVM_2024_REPORT.replace("회 사 명 : (주)제이브이엠", ""),
            "[제이브이엠]사업보고서(2025.03.21).pdf", "(주)제이브이엠"
        )
        self.assertEqual(c["fields"]["employee_count"], "317")

    def test_generic_file_without_cover_does_not_fill_selected_company(self):
        c = extract_pdf_profile_suggestions(
            JVM_2024_REPORT.replace("회 사 명 : (주)제이브이엠", ""),
            "금감원_사업보고서.pdf", "(주)제이브이엠"
        )
        self.assertEqual(c["status"], "wrong_company")

    def test_unreadable_newest_employee_count_never_falls_back(self):
        content = JVM_2024_REPORT.replace(
            "합계 307 - 10 - 317 9.9 18,146 57",
            "합계 307 - 10 - [표 숫자 깨짐]"
        )
        c = extract_pdf_profile_suggestions(content,"제이브이엠.pdf","(주)제이브이엠")
        self.assertEqual(c["status"], "staff_ambiguous")
        self.assertNotIn("employee_count", c["fields"])

    def test_conflicting_staff_sum_rows_are_not_auto_accepted(self):
        content = JVM_2024_REPORT.replace(
            "5. 직원의 육아휴직 등 현황",
            "합계 308 - 10 - 318 9.9 18,146 57\n5. 직원의 육아휴직 등 현황"
        )
        c = extract_pdf_profile_suggestions(content,"제이브이엠.pdf","(주)제이브이엠")
        self.assertEqual(c["status"], "staff_ambiguous")
        self.assertNotIn("employee_count", c["fields"])

    def test_missing_registration_and_foundation_can_be_filled_but_not_overwritten(self):
        content = JVM_2024_REPORT.replace(
            "사업보고서 (2025.03.21)",
            "사업보고서 (2025.03.21)\n설립일: 1996년 7월 1일\n사업자등록번호: 012-34-56789"
        )
        c = extract_pdf_profile_suggestions(content,"제이브이엠.pdf","(주)제이브이엠")
        fields = safe_apply_pdf_suggestions(self.base, c)
        self.assertEqual(fields["employee_count"], "317")
        self.assertEqual(fields["business_registration_number"], "0123456789")
        self.assertNotIn("establishment_date", fields)

    def test_no_pdf_document_persistence_or_automatic_submit(self):
        ui = (ROOT / "app_pages" / "companies.py").read_text(encoding="utf-8")
        self.assertIn('st.file_uploader(', ui)
        self.assertIn("getvalue()", ui)
        self.assertIn("extract_pdf_profile_suggestions(", ui)
        self.assertIn("safe_apply_pdf_suggestions(base, candidate)", ui)
        self.assertIn("st.session_state[widget_key] = value", ui)
        self.assertIn("form_submit_button(", ui)
        self.assertIn("prepare_company_profile_patch(base, edited)", ui)
        self.assertNotIn('db.table("documents").insert', ui)
        self.assertNotIn('db.table("documents").update', ui)
        self.assertNotIn('db.table("company_analyses").update', ui)
        self.assertNotIn('db.table("financial_analyses").update', ui)

    def test_pdf_auto_candidate_processed_only_when_uploaded_bytes_change(self):
        ui = (ROOT / "app_pages" / "companies.py").read_text(encoding="utf-8")
        self.assertIn("st.session_state.get(pdf_marker) != digest", ui)
        self.assertIn('hashlib.sha256(b"staff-table-layout-v2|" + pdf_bytes)', ui)
        self.assertIn("for field in PROFILE_FIELDS:", ui)


if __name__ == "__main__":
    unittest.main()
