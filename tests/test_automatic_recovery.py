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
streamlit.iframe = MagicMock()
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

    def test_email_rate_limit_is_reported(self):
        with patch.dict(sys.modules, {"httpx": MagicMock()}):
            import httpx
            httpx.post.return_value.status_code = 429
            with self.assertRaisesRegex(RuntimeError, "EMAIL_RATE_LIMITED"):
                auth_client.request_password_recovery("user@example.com")

    def test_browser_recovery_form_contains_safety_measures(self):
        streamlit.iframe.reset_mock()
        auth_browser.render_recovery_overlay()
        html = streamlit.iframe.call_args.args[0]
        self.assertIn("host.history.replaceState", html)
        self.assertIn("host.location.hash", html)
        self.assertIn("host.document.body.appendChild", html)
        self.assertIn("host.sessionStorage.removeItem(STORE_KEY)", html)
        self.assertIn('hash.get("type") === "recovery"', html)
        self.assertIn('SUPABASE_URL + "/auth/v1/user"', html)
        self.assertIn("새 비밀번호 설정", html)
        self.assertNotIn("__PUBLIC_KEY__", html)
        self.assertEqual(streamlit.iframe.call_args.kwargs["height"], 1)

if __name__ == "__main__":
    unittest.main()
