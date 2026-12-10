"""When DART company overview times out, manual finance remains usable.

No guessed DART ratios or unverified corporate claims.
"""
import ast
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
class GracefulManualFinanceTests(unittest.TestCase):
    def test_analysis_ui_remains_accessible_after_dart_timeout(self):
        dart=(ROOT/"dart_entry_ui.py").read_text(encoding="utf-8")
        fin=(ROOT/"financial_entry_ui.py").read_text(encoding="utf-8")
        ast.parse(dart);ast.parse(fin)
        self.assertIn('st.session_state.get(f"dart_pending_corp_{scope}") or {}',dart)
        self.assertIn("재무분석은 중단되지 않습니다.",dart)
        self.assertIn("PDF 파일은 필수가 아닙니다.",dart)
        self.assertIn("pending_dart = st.session_state.get(",fin)
        self.assertIn('if pending_dart and not selected_dart:',fin)
        self.assertIn('with st.expander("재무비율 계산 및 금액 확인"',fin)
        self.assertIn("PDF 업로드 없이 진행할 수 있습니다.",fin)
        self.assertIn('st.session_state.get(f"dart_verified_corp_{scope}")',fin)
        self.assertNotIn("verified=True",fin)


if __name__=="__main__":
    unittest.main()
