"""Regression for analysis loading guidance and mobile information cards."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class AnalysisLoadingCardsTests(unittest.TestCase):
    def test_ai_loading_message_wraps_actual_call(self):
        s=(ROOT/"app_pages/analysis.py").read_text(encoding="utf-8")
        ast.parse(s)
        self.assertIn('완료 안내가 표시될 때까지 잠시 기다려 주세요.',s)
        import re
        block=re.search(r'with st\\.spinner\\(\\s*"AI가 사업보고서를[\\s\\S]*?result = run_company_analysis\\(', s)
        self.assertIsNotNone(block)
        self.assertIn('result = run_company_analysis(',block.group(0))
        self.assertNotIn("st.sleep(",s)

    def test_core_five_findings_and_field_questions_are_cards(self):
        s=(ROOT/"app_pages/analysis.py").read_text(encoding="utf-8")
        self.assertIn('for key, label in analysis_labels.items():',s)
        import re
        self.assertRegex(s, r'with st\\.container\\(border=True\\):\\s+st\\.markdown\\(f"\\*\\*\\{label\\}\\*\\*"\\)')
        self.assertRegex(s, r'with st\\.container\\(border=True\\):\\s+st\\.markdown\\(f"\\*\\*질문 \\{i\\}\\*\\*"\\)')
        self.assertIn('st.caption("제시된 자료 근거(AI 추출·독립 검증 전): " + evidence)',s)
        self.assertIn('_analysis_card("risk", "기업 사업 위험요인", risks)',s)

    def test_report_editor_and_basics_are_grouped_without_losing_download(self):
        s=(ROOT/"app_pages/report.py").read_text(encoding="utf-8")
        ast.parse(s)
        self.assertIn('st.subheader("① 보고서 기본정보")\nwith st.container(border=True):',s)
        self.assertIn('with st.container(border=True):\n    with st.container(key="mobile_report_editor"):',s)
        self.assertIn('with st.container(border=True):\n    st.markdown("##### 📥 다운로드 파일 형식 선택")',s)
        self.assertIn("generate_pdf_bytes(edited_report, company_name)",s)
        self.assertIn('st.download_button(',s)

    def test_inspection_inputs_are_boxed_and_preserved(self):
        s=(ROOT/"app_pages/inspection.py").read_text(encoding="utf-8")
        self.assertIn('with st.expander(f"{index}. {display_question}", expanded=(index == 1)):',s)
        self.assertIn('st.form(prefix + "_form")',s)
        self.assertIn('st.form_submit_button(',s)


if __name__=="__main__":
    unittest.main()
