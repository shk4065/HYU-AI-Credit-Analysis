"""Regression guards for the two-choice guest onboarding screen.

No Streamlit, Supabase or DART connection is needed.
"""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app_pages" / "upload.py").read_text(encoding="utf-8")


class GuestUploadChoiceTests(unittest.TestCase):
    def test_first_screen_has_only_two_start_buttons_and_no_default(self):
        first = SOURCE.index('if guest_upload_method not in ("dart", "pdf"):')
        stop = SOURCE.index("        st.stop()", first)
        initial_ui = SOURCE[first:stop]
        self.assertIn('"DART 공시로 시작 (PDF 불필요)"', initial_ui)
        self.assertIn('"파일 업로드로 시작 (PDF·워드·한글·텍스트)"', initial_ui)
        self.assertIn('key="guest_method_choose_dart"', initial_ui)
        self.assertIn('key="guest_method_choose_pdf"', initial_ui)
        self.assertNotIn("st.radio(", initial_ui)
        self.assertNotIn("render_guest_dart_start()", initial_ui)
        self.assertNotIn("st.file_uploader(", initial_ui)
        self.assertNotIn("get_supabase_client()", initial_ui)
        self.assertEqual(initial_ui.count("st.button("), 2)

    def test_two_entry_buttons_are_large_scoped_banner_cards(self):
        first = SOURCE.index('if guest_upload_method not in ("dart", "pdf"):')
        end = SOURCE.index("        st.stop()", first)
        choices = SOURCE[first:end]
        self.assertIn('with st.container(key="guest_start_banner_cards"):', choices)
        self.assertIn('min-height: 176px', choices)
        self.assertIn('font-size: 1.45rem', choices)
        self.assertIn('min-height: 132px', choices)  # Small screens
        self.assertIn('@media (max-width: 640px)', choices)
        self.assertIn('.st-key-guest_start_banner_cards', choices)
        self.assertIn('st.columns(2, gap="large")', choices)
        # Never apply banner dimensions to form/save buttons elsewhere.
        # The other (signed-in) start screen has its own scoped styling.
        guest_tail = SOURCE[end:SOURCE.index('else:\n    # Signed-in users may start')]
        self.assertNotIn('<style>', guest_tail)

    def test_dart_mode_renders_only_dart_before_pdf_widgets(self):
        self.assertIn('if guest_upload_method == "dart":', SOURCE)
        self.assertIn("render_guest_dart_start()", SOURCE)
        self.assertIn('render_next_step("app_pages/analysis.py", label="분석 결과", key="upload_dart")', SOURCE)
        dart_branch = SOURCE.index('if guest_upload_method == "dart":')
        dart_stop = SOURCE.index("        st.stop()", dart_branch)
        pdf_uploader = SOURCE.index("uploaded_files = st.file_uploader(")
        self.assertLess(dart_branch, dart_stop)
        self.assertLess(dart_stop, pdf_uploader)
        self.assertNotIn("get_supabase_client()", SOURCE[dart_branch:dart_stop])
        self.assertNotIn(".insert(", SOURCE[dart_branch:dart_stop])

    def test_other_method_link_resets_only_method_not_company(self):
        self.assertIn('if st.button("← 다른 방식 선택"', SOURCE)
        self.assertIn('st.session_state.pop("guest_upload_method", None)', SOURCE)
        start = SOURCE.index('if st.button("← 다른 방식 선택"')
        end = SOURCE.index("        st.rerun()", start)
        method_reset = SOURCE[start:end]
        self.assertNotIn('company_data', method_reset)
        self.assertNotIn('financial_analysis_result', method_reset)
        self.assertNotIn('supabase', method_reset.lower())

    def test_pdf_forms_and_guest_db_guards_unchanged(self):
        tree = ast.parse(SOURCE)
        self.assertTrue(tree)
        self.assertIn('uploaded_files = st.file_uploader(', SOURCE)
        self.assertIn('key="company_name"', SOURCE)
        self.assertIn('if is_guest:', SOURCE)
        self.assertIn('supabase = get_supabase_client()', SOURCE)
        self.assertIn('if st.button("체험 분석 준비 (저장 안 함)" if is_guest', SOURCE)


if __name__ == "__main__":
    unittest.main()
