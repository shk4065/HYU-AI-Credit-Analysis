"""Landing accessibility and guest/auth separation without real Supabase calls."""
import ast
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
AUTH_SRC = (ROOT / "auth_ui.py").read_text(encoding="utf-8")
MAIN_SRC = (ROOT / "main.py").read_text(encoding="utf-8")


class RerunSentinel(Exception):
    pass


class StreamlitStub:
    def __init__(self, state=None, actions=None):
        self.session_state = state if state is not None else {}
        self.actions = actions or set()
        self.labels = []
        self.reruns = 0

    def markdown(self, text, **kwargs):
        self.labels.append(str(text))

    def caption(self, text, **kwargs):
        self.labels.append(str(text))

    def subheader(self, text, **kwargs):
        self.labels.append(str(text))

    def button(self, label, **kwargs):
        self.labels.append(str(label))
        return kwargs.get("key") in self.actions

    def columns(self, count, **kwargs):
        return [nullcontext() for _ in range(count)]

    def container(self, **kwargs):
        return nullcontext()

    def divider(self):
        pass

    def rerun(self):
        self.reruns += 1
        raise RerunSentinel()

    def info(self, text, **kwargs):
        self.labels.append(str(text))


def load_entry(stub, client=None):
    tree = ast.parse(AUTH_SRC)
    constants = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in (
                    "AUTH_KEYS", "ACCOUNT_INPUT_KEYS"
                ):
                    constants[target.id] = ast.literal_eval(node.value)
    methods = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name in ("_clear_auth_state", "render_auth_choice")
    ]
    namespace = {
        "st": stub,
        "get_current_user_client": lambda: client,
        "render_login": lambda: stub.labels.append("LOGIN_FORM_RENDERED"),
        "render_logout": lambda: stub.labels.append("LOGOUT"),
        **constants,
    }
    exec(compile(ast.Module(body=methods, type_ignores=[]),
                 "<landing-auth>", "exec"), namespace)
    return namespace["render_auth_choice"]


class LandingAuthUiTests(unittest.TestCase):
    def test_new_visitor_sees_intro_and_two_large_choices_in_main_area(self):
        stub = StreamlitStub()
        self.assertEqual(load_entry(stub)(), ("pending", None))
        self.assertIn("🔐 로그인", stub.labels)
        self.assertIn("👀 비로그인 체험", stub.labels)
        self.assertIn("대학 팀 프로젝트", "\n".join(stub.labels))
        self.assertIn("현장실사 질문", "\n".join(stub.labels))
        self.assertNotIn("LOGIN_FORM_RENDERED", stub.labels)
        self.assertNotIn("auth_view", stub.session_state)

    def test_login_choice_shows_form_and_account_help(self):
        state = {}
        choose = StreamlitStub(state, {"auth_welcome_login"})
        with self.assertRaises(RerunSentinel):
            load_entry(choose)()
        self.assertEqual(state["auth_view"], "로그인")
        view = StreamlitStub(state)
        self.assertEqual(load_entry(view)(), ("pending", None))
        self.assertIn("LOGIN_FORM_RENDERED", view.labels)
        for expected in ("아이디 찾기", "비밀번호 찾기", "회원가입", "회원가입 없이 체험하기"):
            self.assertIn(expected, view.labels)

    def test_guest_choice_is_explicit_and_never_uses_login(self):
        state = {}
        start = StreamlitStub(state, {"auth_welcome_guest"})
        with self.assertRaises(RerunSentinel):
            load_entry(start)()
        self.assertEqual(state["auth_view"], "비로그인 체험")
        guest = StreamlitStub(state)
        self.assertEqual(load_entry(guest)(), ("guest", None))
        self.assertNotIn("LOGIN_FORM_RENDERED", guest.labels)
        self.assertIn("← 로그인 / 비로그인 선택으로 돌아가기", guest.labels)

    def test_guest_exit_wipes_ephemeral_data_and_returns_to_first_screen(self):
        state = {
            "auth_view": "비로그인 체험",
            "guest_upload_method": "pdf",
            "company_data": {"sensitive": "fake company"},
            "financial_data": {"private": "123"},
            "company_pdf_uploads": [b"fake sensitive bytes"],
            "register_password": "example-test-only",
            "recovery_email": "example@example.test",
            "dart_verified_corp_guest": "corp code",
            "app_theme": "dark",
        }
        stub = StreamlitStub(state, {"guest_back_to_login"})
        with self.assertRaises(RerunSentinel):
            load_entry(stub)()
        self.assertEqual(state, {"auth_view": "선택", "app_theme": "dark"})

    def test_initial_navigation_cannot_display_before_entry(self):
        self.assertIn('if mode == "pending":', MAIN_SRC)
        self.assertLess(MAIN_SRC.index('if mode == "pending":'),
                        MAIN_SRC.index('pages = ['))
        self.assertIn('st.stop()', MAIN_SRC)
        self.assertIn('key="auth_welcome_choices"', AUTH_SRC)
        self.assertIn('min-height: 126px', MAIN_SRC)
        self.assertIn('max-width: 760px', MAIN_SRC)
        self.assertIn('.st-key-auth_welcome_choices', MAIN_SRC)

    def test_login_fields_and_recovery_are_preserved(self):
        for required in (
            'with st.form("employee_sign_in")',
            'st.text_input("비밀번호", type="password")',
            'request_password_recovery(recovery_email)',
            'with st.form("register_email")',
            'sign_up(email, password)',
            'get_current_user_client()',
        ):
            self.assertIn(required, AUTH_SRC)


if __name__ == "__main__":
    unittest.main()
