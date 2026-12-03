"""Gemini 503 retries only once; never retry quota or authorization failures."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from analysis_modules import company_analysis as ca


class FakeHTTPError(Exception):
    def __init__(self, status_code):
        super().__init__(f"HTTP {status_code}")
        self.status_code = status_code


def completion():
    return SimpleNamespace(choices=[
        SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content=
            '{"business_analysis":{"products_services":"사업 원문에 확인됨"}}'))
    ])


class GeminiTransientRetryTests(unittest.TestCase):
    def call_with(self, events):
        calls = []
        def create(**kwargs):
            calls.append(kwargs)
            next_event = events.pop(0)
            if isinstance(next_event, Exception):
                raise next_event
            return next_event

        fake = SimpleNamespace(chat=SimpleNamespace(
            completions=SimpleNamespace(create=create)))
        with patch.object(ca, "OpenAI", return_value=fake), \
             patch.object(ca.time, "sleep") as sleep, \
             patch.dict(ca.os.environ, {"GEMINI_API_KEY":"fake-test-key", "GEMINI_MODEL":"gemini-2.5-flash-lite"}):
            try:
                result = ca._run_ai({"company_name":"테스트", "raw_text":"제품 사업"}, None)
                return result, calls, sleep.call_count, None
            except Exception as exc:
                return None, calls, sleep.call_count, exc

    def test_503_once_then_success(self):
        result, calls, delays, error = self.call_with([FakeHTTPError(503), completion()])
        self.assertIsNone(error)
        self.assertEqual(len(calls), 2)
        self.assertEqual(delays, 1)
        self.assertEqual(result["business_analysis"]["products_services"], "사업 원문에 확인됨")

    def test_503_twice_stops(self):
        _, calls, delays, error = self.call_with([FakeHTTPError(503), FakeHTTPError(503)])
        self.assertIsInstance(error, FakeHTTPError)
        self.assertEqual(len(calls), 2)
        self.assertEqual(delays, 1)

    def test_429_never_retries(self):
        _, calls, delays, error = self.call_with([FakeHTTPError(429)])
        self.assertIsInstance(error, FakeHTTPError)
        self.assertEqual(len(calls), 1)
        self.assertEqual(delays, 0)


if __name__ == "__main__":
    unittest.main()
