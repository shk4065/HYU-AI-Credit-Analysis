"""Bounded server-side transport for official Open DART disclosure source bytes."""

import base64
import binascii
import json
import re
import urllib.error
import urllib.request


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward the credential to a destination other than the relay.
        return None


def fetch_disclosure(kind, key, **params):
    """Return decoded official data, or None so the original route can retry."""
    if kind not in ("list", "document") or not re.fullmatch(r"[A-Za-z0-9]{32,64}", key or ""):
        return None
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
        limit = 2_050_000 if kind == "list" else 16_050_000
        with urllib.request.build_opener(_NoRedirect()).open(req, timeout=24 if kind == "list" else 14) as response:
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
