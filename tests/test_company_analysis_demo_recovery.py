"""Offline regression checks for the live demo recovery paths."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from analysis_modules.dart_api import DartError, _get

ROOT = Path(__file__).resolve().parents[1]


class CompanyAnalysisDemoRecoveryTests(unittest.TestCase):
    def test_c_dart_timeouts_do_not_silently_repeat(self):
        for endpoint, timeout in (("list.json", 8), ("document.xml", 15)):
            with self.subTest(endpoint=endpoint), patch(
                "analysis_modules.dart_api.urllib.request.urlopen",
                side_effect=TimeoutError("timed out"),
            ) as request:
                with self.assertRaisesRegex(DartError, "시간이 초과"):
                    _get(endpoint, "dummy")
                request.assert_called_once()
                self.assertEqual(request.call_args.kwargs["timeout"], timeout)

    def test_financial_submit_advances_only_successful_company(self):
        path = ROOT / "financial_entry_ui.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        submit = next(node for node in ast.walk(tree) if isinstance(node, ast.If)
                      and isinstance(node.test, ast.Name) and node.test.id == "submitted")
        # Test the success/error path as written without using changing DART or
        # Gemini services or submitting the browser's form to production.
        fn = ast.parse("def submit_test():\n    pass").body[0]
        fn.body = [submit]
        code = compile(ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[])),
                       str(path), "exec")
        for success in (False, True):
            with self.subTest(success=success):
                session = {"analysis_stage_sequential_other": "finance"}
                rerun = MagicMock()
                result = {"status": "success", "company_scope": "guest-test"}
                def analyze(_):
                    if not success:
                        raise ValueError("missing inputs")
                    return result
                env = dict(st=SimpleNamespace(session_state=session, rerun=rerun, error=MagicMock()),
                           submitted=True, build_financial_payload=lambda **kv: kv,
                           run_confirmed_financial_analysis=analyze,
                           company_id="guest-test", scope="guest-test", company_name="테스트",
                           previous_year=2024, current_year=2025, unit="원",
                           previous_values={}, current_values={})
                exec(code, env)
                env["submit_test"]()
                self.assertEqual(session["analysis_stage_sequential_other"], "finance")
                if success:
                    self.assertEqual(session["analysis_stage_sequential_guest-test"], "company")
                    self.assertIs(session["financial_analysis_result"], result)
                    rerun.assert_called_once()
                else:
                    self.assertNotIn("analysis_stage_sequential_guest-test", session)
                    self.assertNotIn("financial_analysis_result", session)
                    rerun.assert_not_called()

    def test_dart_error_keeps_alternate_sources_one_click_away(self):
        import dart_disclosure_ui as ui
        state = {"access_mode": "guest", "dart_verified_corp_guest-test": {
            "corp_name": "테스트", "corp_code": "12345678"}}
        st = MagicMock()
        st.session_state = state
        st.secrets = {"DART_API_KEY": "fake"}
        st.selectbox.side_effect = lambda label, options, **kwargs: state.get(kwargs["key"], options[0])
        st.button.side_effect = lambda label, **kwargs: label == "DART 사업보고서 목록 조회"
        with patch.object(ui, "st", st), patch.object(ui, "_annual_index",
                                                      side_effect=DartError("시간 초과")) as fetch:
            self.assertEqual(ui.render_dart_primary_source("guest-test", "테스트", {"status": "success"}, True),
                             {"mode": "dart"})
            self.assertEqual(state["c_dart_list_error_guest-test"], ("12345678", "시간 초과"))
            pdf = next(call for call in st.button.call_args_list if call.args[0] == "업로드한 PDF로 기업분석")
            pdf.kwargs["on_click"](*pdf.kwargs["args"])
            self.assertEqual(ui.render_dart_primary_source("guest-test", "테스트", {"status": "success"}, True),
                             {"mode": "pdf"})
            fetch.assert_called_once()


if __name__ == "__main__":
    unittest.main()
