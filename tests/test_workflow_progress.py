"""Regression checks for the compact, company-scoped progress indicator."""
import importlib
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class WorkflowProgressTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fake = types.ModuleType("streamlit")
        cls.markups = []
        cls.captions = []
        fake.markdown = lambda text, **kwargs: cls.markups.append(text)
        fake.caption = lambda text: cls.captions.append(text)
        with patch.dict(sys.modules, {"streamlit": fake}):
            sys.path.insert(0, str(ROOT))
            try:
                cls.module = importlib.import_module("ui_progress")
            finally:
                sys.path.pop(0)

    def setUp(self):
        self.markups.clear()
        self.captions.clear()

    def base_state(self):
        return {
            "company_id": "company-1",
            "company_data": {
                "company_id": "company-1",
                "company_info": {"company_name": "공개테스트기업"},
            },
        }

    def test_no_company_is_all_pending(self):
        output = self.module.workflow_state({})
        self.assertEqual(output["statuses"], ("대기", "대기", "대기", "대기"))
        self.assertFalse(output["ready"])

    def test_other_company_result_does_not_count(self):
        state = self.base_state()
        state["financial_analysis_result"] = {
            "status": "success", "company_scope": "company-2"}
        state["company_analysis_result"] = {
            "status": "success", "analysis_mode": "gemini",
            "company_scope": "company-2"}
        state["inspection_results"] = {
            "company_scope": "company-2", "answers": [{"answer": "x"}]}
        self.assertEqual(self.module.workflow_state(state)["statuses"],
                         ("완료", "대기", "대기", "확인 필요"))

    def test_partial_analysis_is_not_complete(self):
        state = self.base_state()
        state["financial_analysis_result"] = {
            "status": "success", "company_scope": "company-1"}
        self.assertEqual(self.module.workflow_state(state)["statuses"][1],
                         "일부 완료")

    def test_complete_analysis_and_inspection(self):
        state = self.base_state()
        state["financial_analysis_result"] = {
            "status": "success", "company_scope": "company-1"}
        state["company_analysis_result"] = {
            "status": "success", "company_scope": "company-1",
            "analysis_mode": "gemini"}
        state["inspection_results"] = {
            "company_scope": "company-1", "answers": []}
        output = self.module.workflow_state(state)
        self.assertEqual(output["statuses"],
                         ("완료", "완료", "기록 있음", "확인 필요"))

    def test_report_not_marked_downloaded_and_html_not_untrusted(self):
        state = self.base_state()
        state["company_data"]["company_info"]["company_name"] = "<script>alert(1)</script>"
        self.module.render_workflow_progress(state, "보고서")
        html = self.markups[-1]
        self.assertIn("workflow-progress", html)
        self.assertIn("workflow-current", html)
        self.assertIn("보고서 완료는 다운로드 후 확인", html)
        self.assertNotIn("<script>", html)

    def test_inspection_save_failure_keeps_report_path_and_answers(self):
        source = (ROOT / "app_pages" / "inspection.py").read_text(encoding="utf-8")
        self.assertIn('st.session_state["inspection_results"] = record', source)
        self.assertIn('with st.spinner("현장실사 내용을 저장하고 있습니다.', source)
        self.assertIn("온라인 저장은 완료되지 않았습니다", source)
        self.assertIn('render_next_step("app_pages/report.py"', source)
        # Do not silently retry POST inserts: that could duplicate saved answers.
        self.assertNotIn("for attempt in range", source)

    def test_inspection_questions_collapsed_but_form_inputs_retained(self):
        source = (ROOT / "app_pages" / "inspection.py").read_text(encoding="utf-8")
        self.assertIn('with st.expander(f"{index}. {display_question}", expanded=(index == 1)):', source)
        self.assertIn('st.text_area("현장실사 답변 및 확인 내용"', source)
        self.assertIn('entries.append({', source)
        import ast
        ast.parse(source)


if __name__ == "__main__":
    unittest.main()
