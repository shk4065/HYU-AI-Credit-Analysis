"""Next-stage navigation tests: browser-safe, no Streamlit server or DB needed.

The shared button must only navigate after an explicit click. Page-level
guards keep it out of incomplete stages and protect current company scope.
"""
import ast
import importlib.util
import sys
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SOURCE = {p: (ROOT / p).read_text(encoding="utf-8") for p in (
    "step_navigation.py", "app_pages/upload.py", "app_pages/analysis.py",
    "app_pages/inspection.py", "main.py",
)}


def renderer_stub(clicked=False):
    stub = ModuleType("streamlit")
    calls = {"buttons": [], "navigation": [], "containers": []}
    def button(label, **kwargs):
        calls["buttons"].append((label, kwargs))
        return clicked
    def navigate(path):
        calls["navigation"].append(path)
    def container(**kwargs):
        calls["containers"].append(kwargs)
        return nullcontext()
    stub.button = button
    stub.switch_page = navigate
    stub.container = container
    with patch.dict(sys.modules, {"streamlit": stub}):
        spec = importlib.util.spec_from_file_location(
            "_test_step_navigation", ROOT / "step_navigation.py",
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module, calls


class NextStepButtonTests(unittest.TestCase):
    def test_all_edited_pages_are_valid_python(self):
        for path, contents in SOURCE.items():
            with self.subTest(path=path):
                ast.parse(contents)

    def test_click_navigates_to_exact_expected_page(self):
        helper, calls = renderer_stub(clicked=True)
        helper.render_next_step(
            "app_pages/analysis.py", label="분석 결과", key="upload_dart",
        )
        self.assertEqual(calls["navigation"], ["app_pages/analysis.py"])
        self.assertEqual(len(calls["buttons"]), 1)
        title, props = calls["buttons"][0]
        self.assertIn("다음 단계", title)
        self.assertIn("분석 결과", title)
        self.assertTrue(props["use_container_width"])
        self.assertEqual(props["type"], "primary")
        self.assertEqual(props["key"], "go_next_upload_dart")

    def test_render_only_never_navigates(self):
        helper, calls = renderer_stub(clicked=False)
        helper.render_next_step(
            "app_pages/report.py", label="보고서 작성", key="inspection_report",
        )
        self.assertEqual(calls["navigation"], [])
        self.assertEqual(len(calls["buttons"]), 1)

    def test_guest_dart_and_pdf_next_button_keep_original_guards(self):
        upload = SOURCE["app_pages/upload.py"]
        self.assertIn('if guest_upload_method == "dart":', upload)
        self.assertIn('render_next_step("app_pages/analysis.py", label="분석 결과", key="upload_dart")', upload)
        self.assertIn('render_next_step("app_pages/analysis.py", label="분석 결과", key="upload_pdf")', upload)
        self.assertIn('if is_guest:', upload)
        self.assertIn('st.stop()', upload)
        self.assertIn('str(selected_company.get("company_id") or "") == str(selected_id)', upload)
        self.assertIn('and (selected_company.get("company_info") or {}).get("company_name") == company_name.strip()', upload)
        self.assertIn('st.session_state["upload_next_ready_scope"] = str(company_id)', upload)
        self.assertIn('str(st.session_state.get("upload_next_ready_scope") or "") == str(selected_id)', upload)
        self.assertIn('supabase = get_supabase_client()', upload)

    def test_analysis_moves_after_success_only(self):
        content = SOURCE["app_pages/analysis.py"]
        self.assertIn('company_result.get("status") == "success":', content)
        self.assertIn('"app_pages/inspection.py", label="현장실사 질문 확인", key="analysis_inspection"', content)
        self.assertIn('result = run_company_analysis(', content)
        self.assertIn('financial_context=financial_result if isinstance(financial_result, dict) else None', content)
        self.assertNotIn('st.switch_page(', content)

    def test_inspection_navigation_requires_session_records(self):
        content = SOURCE["app_pages/inspection.py"]
        self.assertIn('if submitted:', content)
        self.assertIn('st.session_state["inspection_results"] = record', content)
        self.assertIn('if current.get("company_scope") == scope:', content)
        self.assertIn('render_next_step("app_pages/report.py", label="보고서 작성", key="inspection_report")', content)
        self.assertIn('if is_guest:', content)
        self.assertIn('st.stop()', content)

    def test_mobile_touch_area_visible(self):
        content = SOURCE["main.py"]
        self.assertIn('[class*="st-key-next_step_"]', content)
        self.assertIn('min-height: 64px', content)
        self.assertIn('white-space: normal', content)


if __name__ == "__main__":
    unittest.main()
