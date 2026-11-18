"""Regression tests for built-in Supabase email recovery link parsing."""
import sys
import types
import unittest
from unittest.mock import patch

streamlit = types.ModuleType("streamlit")
streamlit.secrets = {"supabase": {"url": "https://example-project.supabase.co"}}
supabase = types.ModuleType("supabase")
supabase.create_client = lambda *_: None
with patch.dict(sys.modules, {"streamlit": streamlit, "supabase": supabase}):
    from auth_client import _recovery_tokens_from_link


class RecoveryLinkTests(unittest.TestCase):
    def test_default_mail_confirmation_url(self):
        result = _recovery_tokens_from_link(
            "https://example-project.supabase.co/auth/v1/verify?token=some-secret-token&type=recovery&redirect_to=https%3A%2F%2Fexample.com"
        )
        self.assertEqual(result, {"token_hash": "some-secret-token"})

    def test_redirected_fragment(self):
        result = _recovery_tokens_from_link(
            "https://example.com/#access_token=access&refresh_token=refresh&type=recovery"
        )
        self.assertEqual(result, {"access_token": "access", "refresh_token": "refresh"})

    def test_other_supabase_project_rejected(self):
        with self.assertRaises(ValueError):
            _recovery_tokens_from_link("https://other.supabase.co/auth/v1/verify?token=x&type=recovery")

    def test_signup_confirmation_not_recovery(self):
        with self.assertRaises(ValueError):
            _recovery_tokens_from_link(
                "https://example-project.supabase.co/auth/v1/verify?token=x&type=signup"
            )

    def test_http_rejected(self):
        with self.assertRaises(ValueError):
            _recovery_tokens_from_link("http://example-project.supabase.co/auth/v1/verify?token=x&type=recovery")


if __name__ == "__main__":
    unittest.main()
