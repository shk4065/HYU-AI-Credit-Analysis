"""Signed-in DART start behavior and database safety checks."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SignedInDartStartTests(unittest.TestCase):
    def test_signed_start_offers_both_methods_and_hides_pdf_in_dart_mode(self):
        source = (ROOT / "app_pages" / "upload.py").read_text(encoding="utf-8")
        ast.parse(source)
        self.assertIn('"DART 공시로 시작 (PDF 불필요)"', source)
        self.assertIn('"파일 업로드로 시작 (PDF·워드·한글·텍스트)"', source)
        self.assertIn('signed_method == "dart"', source)
        self.assertIn('render_signed_in_dart_start()', source)
        self.assertIn('st.session_state.pop("signed_upload_method", None)', source)
        dart_start = source.index('if signed_method == "dart":')
        pdf_uploader = source.index('uploaded_files = st.file_uploader(')
        self.assertLess(dart_start, pdf_uploader)
        self.assertIn('st.stop()', source[dart_start:pdf_uploader])

    def test_dart_start_restores_saved_data_without_overwriting(self):
        source = (ROOT / "signed_in_dart_start.py").read_text(encoding="utf-8")
        ast.parse(source)
        self.assertIn('user = db.auth.get_user().user', source)
        self.assertIn('.eq("user_id", str(user.id))', source)
        self.assertIn('normalized_corp_name(row.get("company_name"))', source)
        self.assertIn('if len(candidates) > 1:', source)
        self.assertIn('if not existing_id:', source)
        self.assertIn('fetch_company_basics(', source)
        self.assertIn('load_company(existing_id)', source)
        self.assertIn('f"dart_verified_corp_{scope}"', source)
        self.assertIn('st.switch_page("app_pages/analysis.py")', source)
        self.assertNotIn('.update(', source)
        self.assertNotIn('.delete(', source)

    def test_direct_official_corporation_lookup_has_identity_guard(self):
        source = (ROOT / "signed_in_dart_start.py").read_text(encoding="utf-8")
        ast.parse(source)
        self.assertIn('고유번호로 기업 확인', source)
        self.assertIn('_json("company.json", api_key, corp_code=direct_code)', source)
        self.assertIn('len(direct_code) != 8 or not direct_code.isdigit()', source)
        self.assertIn('normalized_corp_name(official_name) != normalized_corp_name(query)', source)
        self.assertIn('parse_company_overview(data, direct_code, official_name)', source)
        self.assertIn('expected_stock_code=selected.get("stock_code")', source)
        self.assertIn('st.session_state["signed_dart_start_matches"]', source)

    def test_existing_guest_flow_remains_isolated(self):
        source = (ROOT / "app_pages" / "upload.py").read_text(encoding="utf-8")
        self.assertIn('if st.session_state.get("access_mode") == "guest":', source)
        self.assertIn('render_guest_dart_start()', source)
        self.assertIn('if guest_upload_method == "dart":', source)


if __name__ == "__main__":
    unittest.main()
