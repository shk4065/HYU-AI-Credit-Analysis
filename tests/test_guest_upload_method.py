"""Regression guards for a clean DART-first guest upload screen.

No Streamlit, Supabase or DART connection is needed.
"""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app_pages" / "upload.py").read_text(encoding="utf-8")


class GuestUploadChoiceTests(unittest.TestCase):
    def test_dart_choice_is_default_and_stops_before_pdf_widgets(self):
        self.assertIn('"DART 공시로 시작 (PDF 불필요)"', SOURCE)
        self.assertIn('"PDF 파일로 시작"', SOURCE)
        self.assertIn('key="guest_upload_method"', SOURCE)
        self.assertIn('if guest_upload_method == "DART 공시로 시작 (PDF 불필요)":', SOURCE)
        self.assertIn("render_guest_dart_start()", SOURCE)
        self.assertIn('st.page_link("app_pages/analysis.py"', SOURCE)
        self.assertLess(
            SOURCE.index('if guest_upload_method == "DART 공시로 시작 (PDF 불필요)":'),
            SOURCE.index("        st.stop()", SOURCE.index('if guest_upload_method == "DART 공시로 시작 (PDF 불필요)":')),
        )
        self.assertLess(
            SOURCE.index("        st.stop()", SOURCE.index('if guest_upload_method == "DART 공시로 시작 (PDF 불필요)":')),
            SOURCE.index("uploaded_files = st.file_uploader("),
        )

    def test_pdf_and_profile_forms_remain_available_on_other_path(self):
        tree = ast.parse(SOURCE)
        guest_cases = [
            node for node in ast.walk(tree)
            if isinstance(node, ast.If) and isinstance(node.test, ast.Compare)
            and "guest_upload_method" in ast.unparse(node.test)
        ]
        self.assertEqual(len(guest_cases), 1)
        selected = guest_cases[0]
        self.assertTrue(any(
            isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
            and isinstance(node.value.func, ast.Attribute)
            and node.value.func.attr == "stop"
            for node in selected.body
        ))
        self.assertIn("uploaded_files = st.file_uploader(", SOURCE)
        self.assertIn('key="company_name"', SOURCE)
        self.assertIn("if is_guest:", SOURCE)
        self.assertIn('supabase = get_supabase_client()', SOURCE)

    def test_guest_dart_path_has_no_database_write(self):
        start = SOURCE.index('if guest_upload_method == "DART 공시로 시작 (PDF 불필요)":')
        end = SOURCE.index("        st.stop()", start)
        snippet = SOURCE[start:end]
        self.assertNotIn(".insert(", snippet)
        self.assertNotIn(".update(", snippet)
        self.assertNotIn("get_supabase_client()", snippet)


if __name__ == "__main__":
    unittest.main()
