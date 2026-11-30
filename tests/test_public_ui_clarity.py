"""UI-only regression checks for a simple, role-neutral public experience.

Team ownership remains documented in the project diaries and code comments;
it must not appear in Streamlit labels or client-facing notices.
"""
import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = (
    "main.py", "app_pages/analysis.py", "app_pages/upload.py",
    "app_pages/inspection.py", "app_pages/report.py", "app_pages/companies.py",
    "financial_entry_ui.py", "dart_entry_ui.py", "dart_disclosure_ui.py",
)
ST_UI_METHODS = {
    "title", "header", "subheader", "markdown", "caption", "info", "success",
    "warning", "error", "write", "button", "checkbox", "radio", "selectbox",
    "text_input", "metric", "expander", "form_submit_button",
}
PRIVATE_ROLE = re.compile(r"(?<![A-Za-z0-9])[ABC]팀|[ABC] 담당자|[ABC] 담당")


def user_visible_strings(path):
    tree = ast.parse((ROOT / path).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        if (not isinstance(fn, ast.Attribute) or
            not isinstance(fn.value, ast.Name) or fn.value.id != "st" or
            fn.attr not in ST_UI_METHODS):
            continue
        for member in [*node.args, *(key.value for key in node.keywords)]:
            for leaf in ast.walk(member):
                if isinstance(leaf, ast.Constant) and isinstance(leaf.value, str):
                    yield leaf.value


class PublicUiClarityTests(unittest.TestCase):
    def test_internal_team_roles_are_not_displayed_in_app(self):
        for path in PAGES:
            for label in user_visible_strings(path):
                self.assertIsNone(PRIVATE_ROLE.search(label), f"{path}: {label}")

    def test_c_summary_is_single_layer_with_optional_evidence(self):
        analysis = (ROOT / "app_pages/analysis.py").read_text(encoding="utf-8")
        self.assertIn('st.markdown("#### 기업 핵심 분석")', analysis)
        self.assertIn('with st.expander("상세 근거·보완요인·추가 요청자료"', analysis)
        self.assertIn('st.markdown("#### 현장실사 확인 질문")', analysis)
        self.assertNotIn('st.subheader("C팀 기준 기반 강점·보완요인")', analysis)
        self.assertIn('is_rubric_caution_echo(key, caution)', analysis)

    def test_upload_no_longer_displays_internal_payloads(self):
        upload = (ROOT / "app_pages/upload.py").read_text(encoding="utf-8")
        self.assertNotIn('st.json(company_data)', upload)
        self.assertNotIn('st.json(financial_data)', upload)
        self.assertNotIn("C 담당자 전달 데이터", upload)

    def test_report_has_neutral_criteria_heading(self):
        report = (ROOT / "app_pages/report.py").read_text(encoding="utf-8")
        self.assertIn("5개 평가항목별 강점·보완 근거", report)
        self.assertNotIn("C팀 5개 항목 기준", report)


if __name__ == "__main__":
    unittest.main()
