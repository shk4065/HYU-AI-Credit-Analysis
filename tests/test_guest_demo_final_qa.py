"""No-secret/no-write guards for non-logged-in Streamlit demo mode.

These are static and pure-unit safety checks; they do not impersonate
a real browser session or assert that external AI calls are private.
"""
import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(p):
    return (ROOT / p).read_text(encoding="utf-8")


class GuestDemoGuardTests(unittest.TestCase):
    def test_guest_mode_never_renders_account_company_selector(self):
        main = read("main.py")
        self.assertIn('if mode == "guest":', main)
        self.assertIn("render_company_selector()", main)
        tree = ast.parse(main)
        calls = [
            node for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "render_company_selector"
        ]
        self.assertEqual(len(calls), 1)
        self.assertTrue(any(
            isinstance(node, ast.If)
            and calls[0] in list(ast.walk(node))
            and "else" in ast.dump(node)
            for node in tree.body
        ))

    def test_guest_upload_stops_before_db_saved_company_branch(self):
        upload = read("app_pages/upload.py")
        self.assertIn('if is_guest:', upload)
        self.assertIn('st.stop()', upload)
        self.assertIn('company_id = "guest-" + str(uuid4())', upload)
        self.assertIn("Supabase에는 저장하지 않았습니다.", upload)
        # Guest branch's st.stop() executes before signed-in DB writes.
        guest_start = upload.index('if st.button("체험 분석 준비 (저장 안 함)" if is_guest')
        guest_stop = upload.index('        st.stop()', upload.index('if is_guest:', guest_start))
        first_db_client = upload.index('supabase = get_supabase_client()', guest_start)
        self.assertLess(guest_stop, first_db_client)

    def test_guest_b_and_c_are_save_disabled(self):
        analysis = read("app_pages/analysis.py")
        self.assertIn("supabase = None if is_guest else get_supabase_client()", analysis)
        self.assertIn('st.button("재무분석 결과 Supabase에 저장", disabled=is_guest)', analysis)
        self.assertIn('st.button("기업분석 결과 Supabase에 저장", disabled=is_guest or bool(company_result.get("outage_limited")))', analysis)

    def test_guest_report_is_downloadable_but_not_db_saved(self):
        report = read("app_pages/report.py")
        self.assertIn('if is_guest:', report)
        self.assertIn('st.button("종합 검토의견 Supabase에 저장", disabled=is_guest)', report)
        self.assertIn('st.download_button(', report)
        self.assertIn('if company_id and not is_guest', report)

    def test_guest_inspection_does_not_touch_supabase(self):
        inspection = read("app_pages/inspection.py")
        self.assertIn("if is_guest:", inspection)
        self.assertIn("st.session_state[\"inspection_results\"] = record", inspection)
        self.assertIn('"체험 결과 임시 보관"', inspection)
        self.assertIn("if is_guest:", inspection[inspection.index("def load_latest"):])

    def test_app_uses_nonprivileged_authenticated_client(self):
        client = read("supabase_client.py")
        self.assertIn("get_current_user_client", client)
        self.assertIn("if user_client is None:", client)
        self.assertIn('raise PermissionError(', client)
        self.assertNotIn('service_role_key', client)


if __name__ == "__main__":
    unittest.main()
