"""Bounded server-side transport for official Open DART disclosure source bytes."""

import base64
import binascii
import json
import hmac
import re
import urllib.error
import urllib.request


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward the credential to a destination other than the relay.
        return None


def _binary_document(receipt, key):
    """Optional dedicated HTTPS relay; DART key stays on that server."""
    if not re.fullmatch(r"[0-9]{14}", str(receipt or "")):
        return None
    try:
        import streamlit as st
        url = str(st.secrets.get("DART_DOCUMENT_RELAY_URL", "https://hyu-dart-document-relay.onrender.com")).rstrip("/")
        token = str(st.secrets.get("DART_DOCUMENT_RELAY_TOKEN", "")).strip()
        if not token and url == "https://hyu-dart-document-relay.onrender.com":
            token = hmac.new(key.encode(), b"HYU-DART-RELAY-AUTH-v1", "sha256").hexdigest()
        if not re.fullmatch(r"https://[a-z0-9-]+[.]onrender[.]com", url) or len(token) < 32:
            return None
        req = urllib.request.Request(
            url + "/document/" + receipt,
            headers={"Authorization": "Bearer " + token},
        )
        with urllib.request.build_opener(_NoRedirect()).open(req, timeout=75) as response:
            raw = response.read(25_000_001)
        return raw if 0 < len(raw) <= 25_000_000 and raw.startswith(b"PK") else None
    except Exception:
        return None


def fetch_disclosure(kind, key, **params):
    """Return decoded official data, or None so the original route can retry."""
    if kind not in ("list", "document") or not re.fullmatch(r"[A-Za-z0-9]{32,64}", key or ""):
        return None
    if kind == "document":
        binary = _binary_document(params.get("receipt"), key)
        if binary is not None:
            return binary
    try:
        import streamlit as st

        cfg = st.secrets.get("supabase", {})
        project_url = str(cfg.get("url") or "").rstrip("/")
        if not re.fullmatch(r"https://[a-z0-9-]+\.supabase\.co", project_url):
            return None
        req = urllib.request.Request(
            project_url + "/functions/v1/dart-disclosure-relay",
            data=json.dumps({"kind": kind, **params}).encode(),
            headers={"Content-Type": "application/json", "x-dart-key": key,
                     "apikey": str(cfg.get("publishable_key") or "")},
            method="POST",
        )
        limit = 2_050_000 if kind == "list" else 33_400_000
        with urllib.request.build_opener(_NoRedirect()).open(req, timeout=24 if kind == "list" else 45) as response:
            body = response.read(limit + 1)
        if not (0 < len(body) <= limit):
            return None
        data = json.loads(body)
        if not isinstance(data, dict):
            return None
        if kind == "list":
            return data if str(data.get("status", "")) else None
        return base64.b64decode(data["document_b64"], validate=True)
    except (OSError, TimeoutError, ValueError, TypeError, KeyError, binascii.Error):
        return None
    except Exception:
        # No configuration outside Streamlit or inaccessible secrets.
        return None
