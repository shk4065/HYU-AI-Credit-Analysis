"""Existing company basics are editable without any PDF re-upload.

The editor must patch only changed fields, never touch owner data,
documents or existing B/C/inspection/report outputs.
"""
import unittest
from pathlib import Path

from analysis_modules.company_profile_edit import (
    PROFILE_FIELDS, prepare_company_profile_patch, has_edit_conflict,
)

ROOT = Path(__file__).resolve().parents[1]


def original_company():
    return {
        "company_name": "(주)제이브이엠",
        "industry": "병원·약국 자동화 시스템 및 관련 소프트웨어 개발·제조업",
        "establishment_date": "1996년 7월 1일",
        "employee_count": "320",
        "business_registration_number": None,
        "industry_code": "C29192",
        "industry_name": "용기세척, 포장 및 충전기 제조업",
    }


class SavedCompanyProfileEditTests(unittest.TestCase):
    def test_jvm_employee_change_only_does_not_touch_documents_or_other_columns(self):
        before = original_company()
        proposed = dict(before, employee_count="317")
        self.assertEqual(prepare_company_profile_patch(before, proposed), {
            "employee_count": "317"
        })

    def test_unchanged_form_never_writes(self):
        before = original_company()
        self.assertEqual(prepare_company_profile_patch(before, dict(before)), {})

    def test_edit_one_string_field_does_not_rewrite_employee_or_financial_data(self):
        before = original_company()
        proposed = dict(before, industry="약국 자동화 장비 제조 및 개발업")
        self.assertEqual(prepare_company_profile_patch(before, proposed), {
            "industry": "약국 자동화 장비 제조 및 개발업"
        })

    def test_clear_optional_value_only(self):
        before = dict(original_company(), employee_count="320")
        proposed = dict(before, employee_count="")
        self.assertEqual(prepare_company_profile_patch(before, proposed), {
            "employee_count": None
        })

    def test_optional_registration_preserves_leading_zero(self):
        before = original_company()
        proposed = dict(before, business_registration_number="012-34-56789")
        self.assertEqual(prepare_company_profile_patch(before, proposed), {
            "business_registration_number": "0123456789"
        })

    def test_registration_input_with_letters_is_rejected(self):
        before = original_company()
        proposed = dict(before, business_registration_number="A12-34-56789")
        with self.assertRaises(ValueError):
            prepare_company_profile_patch(before, proposed)

    def test_invalid_employee_numbers_are_rejected(self):
        before = original_company()
        for value in ("-1", "317.5", "three hundred", "1000001"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    prepare_company_profile_patch(before, dict(before, employee_count=value))

    def test_required_company_name_cannot_be_erased(self):
        before = original_company()
        with self.assertRaises(ValueError):
            prepare_company_profile_patch(before, dict(before, company_name=" "))

    def test_no_update_of_id_owner_or_documents_from_submitted_fields(self):
        before = original_company()
        proposed = dict(before, user_id="another-user")
        with self.assertRaises(ValueError):
            prepare_company_profile_patch(before, proposed)
        self.assertNotIn("user_id", PROFILE_FIELDS)
        self.assertNotIn("documents", PROFILE_FIELDS)
        self.assertNotIn("id", PROFILE_FIELDS)

    def test_concurrent_change_to_same_field_requires_reload(self):
        before = original_company()
        latest = dict(before, employee_count="318")
        self.assertTrue(has_edit_conflict(before, latest, ["employee_count"]))
        self.assertFalse(has_edit_conflict(before, latest, ["industry"]))

    def test_editor_only_updates_owned_company_and_not_saved_docs(self):
        ui = (ROOT / "app_pages" / "companies.py").read_text(encoding="utf-8")
        self.assertIn("prepare_company_profile_patch(base, edited)", ui)
        self.assertIn('db.table("companies")', ui)
        self.assertIn(".update(patch)", ui)
        self.assertIn('.eq("id", choice)', ui)
        self.assertIn('.eq("user_id", user_id)', ui)
        self.assertIn('has_edit_conflict(base, latest_response.data[0], patch)', ui)
        self.assertNotIn('db.table("documents").update', ui)
        self.assertNotIn('db.table("financial_analyses").update', ui)
        self.assertNotIn('db.table("company_analyses").update', ui)
        self.assertNotIn('db.table("inspection_results").update', ui)

    def test_editor_is_accessible_without_upload_and_logged_out_state_purged(self):
        source = (ROOT / "app_pages" / "analysis.py").read_text(encoding="utf-8")
        self.assertIn("기업 기본정보만 수정하기 (PDF 재업로드 불필요)", source)
        cleanup = (ROOT / "auth_ui.py").read_text(encoding="utf-8")
        self.assertIn('"profile_edit_"', cleanup)

    def test_existing_company_session_is_updated_without_clearing_results(self):
        ui = (ROOT / "app_pages" / "companies.py").read_text(encoding="utf-8")
        self.assertIn('st.session_state["company_data"] = company_session', ui)
        self.assertIn('st.session_state["profile_edit_epoch"] = epoch + 1', ui)
        self.assertNotIn('st.session_state.pop("financial_analysis_result"', ui)
        self.assertNotIn('st.session_state.pop("company_analysis_result"', ui)


if __name__ == "__main__":
    unittest.main()
