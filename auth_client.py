"""User-scoped Supabase Auth helpers (not yet wired into the production UI).

Never use the server secret key for ordinary user queries. Never cache a
client after assigning a user's access token to it.
"""
import streamlit as st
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
    """Send default Supabase recovery email using implicit (fragment) flow.

    supabase-py starts a PKCE flow, but its code verifier would live in a
    short-lived Python client and could not be recovered on a separate visit.
    The Auth HTTP endpoint accepts a request without code_challenge, producing
    an implicit recovery redirect that our in-browser handler can complete.
    """
    import httpx

    settings = st.secrets["supabase"]
    url = str(settings["url"]).rstrip("/")
    key = str(settings["publishable_key"])
    app_url = "https://hyu-ai-credit-analysis.streamlit.app/"
    response = httpx.post(
        f"{url}/auth/v1/recover",
        params={"redirect_to": app_url},
        headers={"apikey": key, "Content-Type": "application/json"},
        json={"email": email.strip()},
        timeout=15,
    )
    if response.status_code == 429:
        raise RuntimeError("EMAIL_RATE_LIMITED")
    response.raise_for_status()
    return None
