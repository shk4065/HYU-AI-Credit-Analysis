"""Offline regressions for Gemini non-JSON, truncated, or incomplete responses."""
import json
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from analysis_modules.company_analysis import (
    GeminiResponseFormatError,
    _analyze_company_data, _parse_gemini_completion, _run_ai,
)

MODEL = "gemini-3.5-flash"
SENSITIVE = "UNPUBLISHED_TEST_TEXT_NOT_FOR_LOGGING"
COMPANY = {
    "company_name": "테스트기업",
    "source_sheet": "DART",
    "raw_text": SENSITIVE + " 회사의 주요 제품은 IoT 반도체이며 매출이 발생합니다.",
    "rows": [{"확인 내용": "IoT 반도체 제품 매출"}],
}
VALID = json.dumps({"business_analysis": {
    "products_services": "원문에 있는 IoT 반도체 제품",
    "business_model": "", "technology": "", "market": "", "growth_prospects": "",
}}, ensure_ascii=False)


def fake(text=VALID, finish_reason="stop"):
    return SimpleNamespace(choices=[
        SimpleNamespace(message=SimpleNamespace(content=text),
                        finish_reason=finish_reason)
    ])


class GeminiJsonRecoveryTests(unittest.TestCase):
    def test_json_output_success_no_extra_request(self):
        client = MagicMock()
        client.chat.completions.create.return_value = fake()
        with patch("analysis_modules.company_analysis.OpenAI", return_value=client), \
             patch.dict("os.environ", {"GEMINI_API_KEY": "dummy", "GEMINI_MODEL": MODEL}):
            result = _run_ai(COMPANY, {"financial_context": "test"})
        self.assertEqual(client.chat.completions.create.call_count, 1)
        self.assertEqual(result["business_analysis"]["products_services"],
                         "원문에 있는 IoT 반도체 제품")
        req = client.chat.completions.create.call_args.kwargs
        self.assertEqual(req["max_tokens"], 12288)
        self.assertIn(SENSITIVE, req["messages"][1]["content"])

    def test_invalid_model_json_recovers_once_with_unchanged_source(self):
        client = MagicMock()
        client.chat.completions.create.side_effect = [
            fake("INVALID NOT JSON"), fake()
        ]
        with patch("analysis_modules.company_analysis.OpenAI", return_value=client), \
             patch.dict("os.environ", {"GEMINI_API_KEY": "dummy", "GEMINI_MODEL": MODEL}):
            result = _run_ai(COMPANY)
        self.assertEqual(result["business_analysis"]["products_services"],
                         "원문에 있는 IoT 반도체 제품")
        self.assertEqual(client.chat.completions.create.call_count, 2)
        kwargs = [c.kwargs for c in client.chat.completions.create.call_args_list]
        self.assertEqual(kwargs[0]["messages"][1]["content"],
                         kwargs[1]["messages"][1]["content"])
        self.assertIn(SENSITIVE, kwargs[1]["messages"][1]["content"])
        self.assertIn("완전한 하나의 JSON 객체", kwargs[1]["messages"][0]["content"])

    def test_nonjson_server_reply_recovers_once(self):
        client = MagicMock()
        client.chat.completions.create.side_effect = [
            json.JSONDecodeError("invalid json", "<html>bad response</html>", 0),
            fake()
        ]
        with patch("analysis_modules.company_analysis.OpenAI", return_value=client), \
             patch.dict("os.environ", {"GEMINI_API_KEY": "dummy", "GEMINI_MODEL": MODEL}):
            _run_ai(COMPANY)
        self.assertEqual(client.chat.completions.create.call_count, 2)

    def test_truncated_output_fails_closed_after_one_retry(self):
        client = MagicMock()
        client.chat.completions.create.return_value = fake(
            VALID, finish_reason="length"
        )
        with patch("analysis_modules.company_analysis.OpenAI", return_value=client), \
             patch.dict("os.environ", {"GEMINI_API_KEY": "dummy", "GEMINI_MODEL": MODEL}):
            with self.assertRaises(GeminiResponseFormatError) as caught:
                _run_ai(COMPANY)
        self.assertEqual(caught.exception.phase, "truncated")
        self.assertEqual(client.chat.completions.create.call_count, 2)

    def test_both_invalid_model_replies_fail_and_do_not_claim_success(self):
        client = MagicMock()
        client.chat.completions.create.return_value = fake("not JSON")
        with patch("analysis_modules.company_analysis.OpenAI", return_value=client), \
             patch.dict("os.environ", {"GEMINI_API_KEY": "dummy", "GEMINI_MODEL": MODEL}):
            result = _analyze_company_data(COMPANY)
        self.assertEqual(result["status"], "error")
        self.assertNotEqual(result["analysis_mode"], "gemini")
        self.assertEqual(client.chat.completions.create.call_count, 2)
        self.assertTrue(any("응답 형식 오류" in err for err in result["errors"]))
        self.assertNotIn(SENSITIVE, " ".join(result["errors"]))

    def test_http_429_does_not_retry_as_json_decode_error(self):
        client = MagicMock()
        exc = RuntimeError("quota; sensitive credentials must not display")
        exc.status_code = 429
        client.chat.completions.create.side_effect = exc
        with patch("analysis_modules.company_analysis.OpenAI", return_value=client), \
             patch.dict("os.environ", {"GEMINI_API_KEY": "dummy", "GEMINI_MODEL": MODEL}):
            result = _analyze_company_data(COMPANY)
        self.assertEqual(result["status"], "error")
        self.assertEqual(client.chat.completions.create.call_count, 1)
        self.assertIn("사용량", " ".join(result["errors"]))
        self.assertNotIn("sensitive credentials", " ".join(result["errors"]))

    def test_invalid_trailing_equals_in_model_setting_never_calls_api(self):
        client = MagicMock()
        with patch("analysis_modules.company_analysis.OpenAI", return_value=client), \
             patch.dict("os.environ", {"GEMINI_API_KEY": "dummy",
                                       "GEMINI_MODEL": "gemini-3.5-flash="}):
            result = _analyze_company_data(COMPANY)
        self.assertEqual(result["status"], "error")
        self.assertIn("모델 설정값", " ".join(result["errors"]))
        client.assert_not_called()

    def test_unexpected_json_shape_is_not_mislabeled_complete(self):
        with self.assertRaises(GeminiResponseFormatError) as caught:
            _parse_gemini_completion(fake('{"message":"retry later"}'))
        self.assertEqual(caught.exception.phase, "missing_fields")

    def test_blocked_response_has_no_second_attempt(self):
        client = MagicMock()
        client.chat.completions.create.return_value = fake(
            "", finish_reason="content_filter"
        )
        with patch("analysis_modules.company_analysis.OpenAI", return_value=client), \
             patch.dict("os.environ", {"GEMINI_API_KEY": "dummy", "GEMINI_MODEL": MODEL}):
            with self.assertRaises(GeminiResponseFormatError) as caught:
                _run_ai(COMPANY)
        self.assertEqual(caught.exception.phase, "blocked")
        self.assertEqual(client.chat.completions.create.call_count, 1)


if __name__ == "__main__":
    unittest.main()
