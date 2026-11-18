"""Password recovery regression checks without live email or private tokens."""
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

streamlit = types.ModuleType("streamlit")
streamlit.secrets = {"supabase": {
    "url": "https://example-project.supabase.co",
    "publishable_key": "sb_publishable_test",
}}
streamlit.html = MagicMock()
supabase = types.ModuleType("supabase")
supabase.create_client = MagicMock()
with patch.dict(sys.modules, {"streamlit": streamlit, "supabase": supabase}):
    import auth_browser
    import auth_client


class RecoveryTests(unittest.TestCase):
    def test_email_request_without_pkce_code_challenge(self):
        with patch.dict(sys.modules, {"httpx": MagicMock()}) as modules:
            import httpx
            auth_client.request_password_recovery("user@example.com")
            kwargs = httpx.post.call_args.kwargs
            self.assertEqual(kwargs["json"], {"email": "user@example.com"})
            self.assertNotIn("code_challenge", kwargs["json"])
            self.assertEqual(kwargs["params"]["redirect_to"],
                             "https://hyu-ai-credit-analysis.streamlit.app/")
            self.assertEqual(kwargs["headers"]["apikey"], "sb_publishable_test")

    def test_browser_recovery_form_contains_safety_measures(self):
        streamlit.html.reset_mock()
        auth_browser.render_recovery_overlay()
        html = streamlit.html.call_args.args[0]
        self.assertIn("history.replaceState", html)
        self.assertIn("sessionStorage.removeItem(STORE_KEY)", html)
        self.assertIn('hash.get("type") === "recovery"', html)
        self.assertIn('SUPABASE_URL + "/auth/v1/user"', html)
        self.assertIn("새 비밀번호 설정", html)
        self.assertNotIn("__PUBLIC_KEY__", html)
        self.assertTrue(streamlit.html.call_args.kwargs["unsafe_allow_javascript"])

if __name__ == "__main__":
    unittest.main()
