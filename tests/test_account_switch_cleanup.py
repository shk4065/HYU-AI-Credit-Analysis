"""Session-account switch regression: do not retain prior user's PDF bytes or form data.

Exercises the real auth_ui cleanup function extracted from AST without connecting
to Supabase, so CI never handles credentials or production company records.
"""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load_cleanup(session_state):
    source = (ROOT / "auth_ui.py").read_text(encoding="utf-8")
    module = ast.parse(source)
    constants = {}
    for node in module.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in (
                    "AUTH_KEYS", "ACCOUNT_INPUT_KEYS"
                ):
                    constants[target.id] = ast.literal_eval(node.value)
    cleanup = next(
        node for node in module.body
        if isinstance(node, ast.FunctionDef) and node.name == "_clear_auth_state"
    )
    namespace = {"st": SimpleNamespace(session_state=session_state), **constants}
    exec(compile(ast.Module(body=[cleanup], type_ignores=[]),
                 "<auth-cleanup>", "exec"), namespace)
    return namespace["_clear_auth_state"]


class AccountSwitchTests(unittest.TestCase):
    def test_logout_clears_company_inputs_and_uploaded_pdf(self):
        session_state = {
            "auth_access_token": "token-from-account-A",
            "auth_refresh_token": "refresh-from-account-A",
            "auth_user_id": "id-A",
            "auth_email": "not-a-real-address",
            "company_pdf_uploads": [b"private account A PDF bytes"],
            "company_name": "account A private company",
            "business_type": "secret category",
            "established_date": "date",
            "employee_count": "320",
            "business_registration_number": "1234567890",
            "industry_code": "11111",
            "industry_name": "private industry",
            "ksic_search": "private search",
            "ksic_verified_selection": "private selection",
            "b_fin_candidate_preview": {"secret": 1234},
            "c_analysis_source_some-company": "private-document.pdf",
            "financial_data": {"secret": 1234},
            "financial_analysis_result": {"secret": 1234},
            "company_analysis_result": {"secret": 1234},
            "company_id": "company-A",
            "company_data": {"secret": 1234},
            "inspection_results": {"secret": 1234},
            "inspection_12345_status": "확인 완료",
            "review_opinion_A": "private review",
            "report_editor_A": "private report",
            "b_fin_A_curr_revenue": "1234",
            "auth_view": "회원가입",
            "_supabase_client": "old cache",
            "_supabase_client_identity": "old identity",
            "app_theme": "dark",
        }
        load_cleanup(session_state)()
        self.assertEqual(session_state, {
            "auth_view": "로그인", "app_theme": "dark"
        })

    def test_logout_on_empty_session_is_safe(self):
        state = {}
        load_cleanup(state)()
        self.assertEqual(state, {"auth_view": "로그인"})

    def test_upload_widget_has_explicit_key_for_per_session_cleanup(self):
        content = (ROOT / "app_pages" / "upload.py").read_text(encoding="utf-8")
        self.assertIn('key="company_pdf_uploads"', content)
        self.assertIn('accept_multiple_files=True', content)

    def test_login_client_never_uses_a_service_role_key(self):
        auth_client = (ROOT / "auth_client.py").read_text(encoding="utf-8")
        supabase_client = (ROOT / "supabase_client.py").read_text(encoding="utf-8")
        self.assertIn('cfg.get("publishable_key")', auth_client)
        self.assertIn("get_current_user_client()", supabase_client)
        self.assertNotIn("st.cache_resource", auth_client)

    def test_user_switch_starts_without_old_financial_and_company_results(self):
        state = {
            "company_data": {"company_id":"A"},
            "financial_analysis_result":{"owner":"A"},
            "company_analysis_result":{"owner":"A"},
            "inspection_results":{"owner":"A"},
            "review_opinion_hash_A":"old input",
            "review_opinion_loaded_A":True,
        }
        load_cleanup(state)()
        self.assertEqual(state, {"auth_view":"로그인"})


if __name__ == "__main__":
    unittest.main()
