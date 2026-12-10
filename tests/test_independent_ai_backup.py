"""Offline provider routing, source privacy, and genuine AI result tests."""
import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch, MagicMock
from pathlib import Path
from analysis_modules import company_analysis as ca
from analysis_modules import ai_backup as ab

class HTTP(Exception):
    def __init__(self, status): self.status_code = status

def completion():
    return SimpleNamespace(choices=[SimpleNamespace(finish_reason="stop",
        message=SimpleNamespace(content=json.dumps({"business_analysis":{"products_services":"공시 원문"}, "field_inspection_questions":[{"question":"실제 판매 실적은?"}]})))])

class BackupTests(unittest.TestCase):
    def test_gemini_success_no_backup(self):
        with patch.object(ca, "_run_ai", return_value={"business_analysis":{"products_services":"원문"}}), patch.object(ca,"backup_completion") as backup:
            ca._run_ai_with_backup({"raw_text":"원문"}, {}, "test-key")
            backup.assert_not_called()

    def test_503_switches_once_and_preserves_provider(self):
        with patch.object(ca, "_run_ai", side_effect=HTTP(503)), patch.object(ca,"backup_completion", return_value=completion()) as backup:
            result = ca._run_ai_with_backup({"raw_text":"원문"}, {"indicators":{"current_ratio":120}}, "test-key")
            backup.assert_called_once()
            payload = json.loads(backup.call_args.args[2][1]["content"])
            self.assertEqual(payload["raw_text"], "원문")
            self.assertEqual(payload["financial_analysis"]["indicators"]["current_ratio"], 120)
            merged = ca._merge_ai({"business_analysis":{}},result)
            self.assertEqual(merged["analysis_mode"],"groq")
            self.assertEqual(merged["ai_model"],"openai/gpt-oss-120b")

    def test_no_key_or_auth_error_no_backup(self):
        for status,key in [(503,""),(401,"test-key"),(403,"test-key"),(404,"test-key")]:
            with patch.object(ca,"_run_ai",side_effect=HTTP(status)), patch.object(ca,"backup_completion") as backup:
                with self.assertRaises(HTTP): ca._run_ai_with_backup({"raw_text":"원문"}, {}, key)
                backup.assert_not_called()

    def test_blocked_no_backup(self):
        with patch.object(ca,"_run_ai",side_effect=ca.GeminiResponseFormatError("blocked","blocked")), patch.object(ca,"backup_completion") as backup:
            with self.assertRaises(ca.GeminiResponseFormatError): ca._run_ai_with_backup({"raw_text":"원문"}, {}, "test-key")
            backup.assert_not_called()

    def test_backup_fails_closed(self):
        with patch.object(ca,"_run_ai",side_effect=HTTP(503)), patch.object(ca,"backup_completion",side_effect=HTTP(429)) as backup:
            with self.assertRaises(ab.BackupUnavailable): ca._run_ai_with_backup({"raw_text":"원문"}, {}, "test-key")
            backup.assert_called_once()

    def test_groq_fixed_endpoint_and_bounded_output_no_sdk_retry(self):
        import sys
        from types import ModuleType
        module=ModuleType("openai")
        module.OpenAI=MagicMock()
        with patch.dict(sys.modules,{"openai":module}):
            ab.backup_completion("test-key", "openai/gpt-oss-120b", [{"role":"user","content":"JSON"}], json_mode=True)
        self.assertEqual(module.OpenAI.call_args.kwargs["base_url"],"https://api.groq.com/openai/v1")
        self.assertEqual(module.OpenAI.call_args.kwargs["max_retries"],0)
        request = module.OpenAI.return_value.chat.completions.create.call_args.kwargs
        self.assertLessEqual(request["max_completion_tokens"],2300)
        self.assertEqual(request["reasoning_effort"],"low")

    def test_successful_excerpt_is_neutral_but_scope_remains_disclosed(self):
        root = Path(__file__).resolve().parents[1]
        page = (root / "app_pages/analysis.py").read_text()
        report = (root / "app_pages/report.py").read_text()
        self.assertIn('reduced = bool(company_result.get("ai_reduced_source") or company_result.get("gemini_reduced_source"))', page)
        self.assertIn('st.caption(f"분석 모델: {model_label} · {scope_label}")', page)
        self.assertNotIn('st.warning("장애 복구용 원문 발췌본으로 분석했습니다.', page)
        self.assertIn('분석 범위: 핵심 원문 발췌 · 전체 공시 원문 별도 확인 필요', report)
        self.assertIn('AI 장애 대체 모드 · 원문 기반 제한 분석이며 생성형 AI 분석 결과가 아닙니다.', page)

    def test_private_source_explicit_consent_and_result_wiring(self):
        root=Path(__file__).resolve().parents[1]
        analysis=(root/"app_pages/analysis.py").read_text()
        report=(root/"app_pages/report.py").read_text()
        self.assertIn('or allow_private_backup else ""',analysis)
        self.assertIn('value=False, key=f"c_backup_consent_',analysis)
        self.assertIn('backup_key=report_backup_key if report_backup_consent else ""',report)
        self.assertIn('get("analysis_mode") in ("gemini", "openai", "groq")', (root/"ui_progress.py").read_text())

if __name__=="__main__": unittest.main()
