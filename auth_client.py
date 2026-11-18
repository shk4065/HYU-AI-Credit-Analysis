"""User-scoped Supabase Auth helpers (not yet wired into the production UI).

Never use the server secret key for ordinary user queries. Never cache a
client after assigning a user's access token to it.
"""
import streamlit as st
from urllib.parse import urlsplit, parse_qs
from supabase import create_client


def get_public_client():
    """Create an isolated client for a single authentication operation."""
    cfg = st.secrets["supabase"]
    key = cfg.get("publishable_key")
    if not key:
        raise RuntimeError(
            "Streamlit Secrets의 [supabase]에 publishable_key를 설정해야 합니다."
        )
    return create_client(cfg["url"], key)


def sign_in(email: str, password: str):
    client = get_public_client()
    response = client.auth.sign_in_with_password(
        {"email": email.strip(), "password": password}
    )
    if not response.session or not response.user:
        raise RuntimeError("로그인 세션을 발급받지 못했습니다.")
    return response


def get_user_client(access_token: str, refresh_token: str):
    """Return a fresh per-user client; caller must manage refresh and expiry."""
    client = get_public_client()
    client.auth.set_session(access_token, refresh_token)
    return client


def sign_out(access_token: str, refresh_token: str):
    client = get_user_client(access_token, refresh_token)
    client.auth.sign_out()


def exchange_invite_token_hash(token_hash: str, otp_type: str = "invite"):
    """Verify an invite/recovery token hash received in a server-visible URL.

    Supabase default fragment (#access_token=...) is not visible to Streamlit's
    Python backend. Configure an explicit token_hash URL template before use.
    """
    if otp_type not in ("invite", "recovery"):
        raise ValueError("지원하지 않는 인증 유형입니다.")
    client = get_public_client()
    return client.auth.verify_otp({"token_hash": token_hash, "type": otp_type})


def sign_up(email: str, password: str):
    """Register an email/password account; confirmation email may be required."""
    client = get_public_client()
    return client.auth.sign_up({
        "email": email.strip(),
        "password": password,
    })


def request_password_recovery(email: str):
    """Request a recovery message without exposing whether the account exists."""
    client = get_public_client()
    return client.auth.reset_password_for_email(email.strip())



def _recovery_tokens_from_link(link: str):
    """Parse the default Supabase recovery link without logging its secret token.

    Accept the original email verification URL or its redirected URL carrying
    access and refresh tokens in the fragment. Verification happens only against
    the configured Supabase project, never an arbitrary URL host.
    """
    link = link.strip()
    if not link or len(link) > 8192:
        raise ValueError("복구 링크를 확인해 주세요.")
    parsed = urlsplit(link)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("올바른 HTTPS 복구 링크를 입력해 주세요.")

    expected = urlsplit(str(st.secrets["supabase"]["url"])).hostname
    query = parse_qs(parsed.query)
    fragment = parse_qs(parsed.fragment)

    if parsed.hostname == expected and parsed.path.rstrip("/") == "/auth/v1/verify":
        if query.get("type", [""])[0] != "recovery":
            raise ValueError("비밀번호 복구용 이메일 링크가 아닙니다.")
        token_hash = query.get("token", query.get("token_hash", [""]))[0]
        if not token_hash:
            raise ValueError("이메일 링크에 복구 인증 정보가 없습니다.")
        return {"token_hash": token_hash}

    if fragment.get("type", [""])[0] != "recovery":
        raise ValueError("메일에서 복구 링크를 복사해 입력해 주세요.")
    access = fragment.get("access_token", [""])[0]
    refresh = fragment.get("refresh_token", [""])[0]
    if not access or not refresh:
        raise ValueError("복구 링크의 인증 정보가 누락되었습니다.")
    return {"access_token": access, "refresh_token": refresh}


def reset_password_with_recovery_link(link: str, new_password: str):
    """Recover using default email link; do not persist the recovery session."""
    tokens = _recovery_tokens_from_link(link)
    client = get_public_client()
    if "token_hash" in tokens:
        confirmation = client.auth.verify_otp({
            "token_hash": tokens["token_hash"],
            "type": "recovery",
        })
        if not confirmation.session or not confirmation.user:
            raise ValueError("인증되지 않은 복구 링크입니다.")
    else:
        client.auth.set_session(tokens["access_token"], tokens["refresh_token"])
    try:
        client.auth.update_user({"password": new_password})
    finally:
        try:
            client.auth.sign_out()
        except Exception:
            pass
