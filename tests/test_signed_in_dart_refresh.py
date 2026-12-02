"""DART profile reload guards for signed-in saved companies."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SignedInDartRefreshTests(unittest.TestCase):
    def test_new_ui_is_valid_python_and_no_auto_save(self):
        src = (ROOT / "dart_profile_refresh_ui.py").read_text(encoding="utf-8")
        ast.parse(src)
        self.assertIn('if st.button("DART 기업 기본정보 다시 조회"', src)
        self.assertIn('if st.button("선택한 법인의 기업개황 가져오기"', src)
        self.assertIn('if st.button("비어 있는 기본정보만 저장"', src)
        self.assertIn('normalized_corp_name(row.get("corp_name")) == expected', src)
        self.assertIn('not _nonempty(fresh.get(field))', src)
        self.assertIn('.eq("id", company_id)', src)
        self.assertIn('st.session_state["company_data"] = company_data', src)
        self.assertNotIn('.insert(', src)
        self.assertNotIn('.delete(', src)

    def test_only_signed_in_session_has_database_refresh_controls(self):
        analysis = (ROOT / "app_pages" / "analysis.py").read_text(encoding="utf-8")
        report = (ROOT / "app_pages" / "report.py").read_text(encoding="utf-8")
        self.assertIn('if not is_guest and company_id and company_info.get("company_name"):', analysis)
        self.assertIn('render_signed_in_dart_basics_refresh(', analysis)
        self.assertIn('DART 기업 기본정보 다시 조회하기', report)


if __name__ == "__main__":
    unittest.main()
