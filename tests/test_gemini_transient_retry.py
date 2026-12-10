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
    def call_with(self, events, model="gemini-2.5-flash-lite", raw_text="제품 사업"):
        calls = []
        def create(**kwargs):
            calls.append(kwargs)
            next_event = events.pop(0)
            if isinstance(next_event, Exception):
                raise next_event
            return next_event

        fake = SimpleNamespace(chat=SimpleNamespace(
            completions=SimpleNamespace(create=create)))
        def native(key, request):
            return create(**request)
        with patch.object(ca, "_native_gemini_completion", side_effect=native), \
             patch.object(ca, "OpenAI", return_value=fake), \
             patch.object(ca.time, "sleep") as sleep, \
             patch.dict(ca.os.environ, {"GEMINI_API_KEY":"fake-test-key", "GEMINI_MODEL":model}):
            try:
                result = ca._run_ai({"company_name":"테스트", "raw_text":raw_text}, None)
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

    def test_primary_503_twice_switches_to_supported_lite(self):
        result, calls, delays, error = self.call_with(
            [FakeHTTPError(503), FakeHTTPError(503), completion()], "gemini-3.5-flash-lite")
        self.assertIsNone(error)
        self.assertEqual([c["model"] for c in calls],
                         ["gemini-3.5-flash-lite", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"])
        self.assertEqual(delays, 2)
        self.assertTrue(result["_gemini_fallback_used"])
        self.assertEqual(result["_gemini_model_used"], "gemini-3.1-flash-lite")
        self.assertEqual(len({c["messages"][1]["content"] for c in calls}), 1)

    def test_both_models_unavailable_stops_at_three_requests(self):
        _, calls, delays, error = self.call_with(
            [FakeHTTPError(503)] * 3, "gemini-3.5-flash-lite")
        self.assertEqual(len(calls), 3)
        self.assertEqual(delays, 2)
        self.assertEqual(error.gemini_attempted_models, ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite"))

    def test_fallback_auth_or_quota_stops_and_does_not_loop(self):
        for status in (401, 403, 404, 429):
            with self.subTest(status=status):
                _, calls, delays, error = self.call_with(
                    [FakeHTTPError(503), FakeHTTPError(503), FakeHTTPError(status)],
                    "gemini-3.5-flash-lite")
                self.assertEqual(len(calls), 3)
                self.assertEqual(error.status_code, status)

    def test_json_and_overload_share_hard_budget(self):
        import json
        _, calls, delays, error = self.call_with(
            [json.JSONDecodeError("bad", "", 0), FakeHTTPError(503), FakeHTTPError(503)],
            "gemini-3.5-flash-lite")
        self.assertEqual(len(calls), 3)
        self.assertEqual(error.status_code, 503)

    def test_native_route_uses_same_google_and_json_contract(self):
        import json
        from unittest.mock import MagicMock
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({
            "candidates": [{"finishReason": "STOP", "content": {"parts": [
                {"thought": True, "text": "private reasoning"}, {"text": '{"business_analysis":{"products_services":"원문"}}'}]}}]
        }).encode()
        request = {"model": "gemini-3.1-flash-lite", "max_tokens": 12288,
                   "messages": [{"content": "system"}, {"content": "same source"}]}
        with patch.object(ca.urllib.request, "urlopen", return_value=response) as call:
            result = ca._parse_gemini_completion(ca._native_gemini_completion("dummy", request))
        req = call.call_args.args[0]
        self.assertEqual(req.full_url, "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent")
        self.assertEqual(json.loads(req.data)["contents"][0]["parts"][0]["text"], "same source")
        self.assertEqual(result["business_analysis"]["products_services"], "원문")

    def test_outage_limited_no_network_and_not_mislabeled(self):
        with patch.object(ca, "_run_ai", side_effect=AssertionError("no AI request")):
            result = ca.run_outage_limited_analysis("회사명: 테스트기업\n주요 제품은 센서 시스템입니다.\n제품 매출 및 고객 계약은 확인이 필요합니다.")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["analysis_mode"], "fallback")
        self.assertTrue(result["outage_limited"])
        self.assertTrue(result["field_inspection_questions"])
        self.assertEqual(result["risk_factors"], [])

    def test_long_source_recovery_uses_bounded_verbatim_excerpts(self):
        import json
        source = "\n".join(f"{term} {i} 원문 근거 " + "내용 " * 80
                           for term in ("제품", "매출", "기술", "시장", "성장") for i in range(100))
        result, calls, delays, error = self.call_with(
            [FakeHTTPError(503), FakeHTTPError(503), completion()],
            "gemini-3.5-flash-lite", source)
        self.assertIsNone(error)
        texts = [json.loads(c["messages"][1]["content"])["raw_text"] for c in calls]
        self.assertEqual(texts[0], source)
        self.assertLessEqual(len(texts[1]), 16000)
        self.assertEqual(texts[1], texts[2])
        self.assertTrue(all(line in source.splitlines() for line in texts[1].splitlines()))
        for term in ("제품", "매출", "기술", "시장", "성장"):
            self.assertIn(term, texts[1])
        self.assertTrue(result["_gemini_reduced_source"])
        self.assertEqual(calls[-1]["max_tokens"], 8192)

    def test_429_never_retries(self):
        _, calls, delays, error = self.call_with([FakeHTTPError(429)])
        self.assertIsInstance(error, FakeHTTPError)
        self.assertEqual(len(calls), 1)
        self.assertEqual(delays, 0)


if __name__ == "__main__":
    unittest.main()
