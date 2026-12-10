"""Restricted, server-side alternative route to official Open DART.

Streamlit Community Cloud may time out reaching Open DART directly.
Supabase pg_net has been independently verified to reach the official
company.json endpoint (HTTP 200, DART status 010 for a deliberately invalid
test key). Relay requests use the existing project Supabase URL and the DART
key from server-side Streamlit Secrets. Never persist or print that key.
No company/user database tables are accessed by this module.
"""
import hashlib
import json
import re
import threading
import time
import urllib.error
import urllib.request

_ALLOWED = frozenset({"company.json", "empSttus.json", "fnlttSinglAcntAll.json"})
_CACHE = {}
_LOCK = threading.Lock()
_TTL_SECONDS = 1800
_MAX_BYTES = 2_000_000


def fetch_official_dart_via_supabase(endpoint, api_key, params):
    """Return official DART JSON bytes or None when relay is unavailable.

    None means caller may try the original direct network path. Responses with
    a nonzero official DART status are returned unchanged to the existing
    authentication / data-availability checks (never treated as success).
    """
    if endpoint not in _ALLOWED or not re.fullmatch(r"[A-Za-z0-9]{32,64}", api_key or ""):
        return None
    code = str(params.get("corp_code", ""))
    if not re.fullmatch(r"\d{8}", code):
        return None
    request_params = {"corp_code": code}
    if endpoint != "company.json":
        year = str(params.get("bsns_year", ""))
        report = str(params.get("reprt_code", ""))
        if not re.fullmatch(r"\d{4}", year) or not re.fullmatch(r"\d{5}", report):
            return None
        request_params.update({"bsns_year": year, "reprt_code": report})
    if endpoint == "fnlttSinglAcntAll.json":
        scope = str(params.get("fs_div", ""))
        if scope not in ("CFS", "OFS"):
            return None
        request_params["fs_div"] = scope

    fingerprint = hashlib.sha256(api_key.encode("utf-8")).hexdigest()
    cache_key = (fingerprint, endpoint, tuple(sorted(request_params.items())))
    with _LOCK:
        cached = _CACHE.get(cache_key)
        if cached is not None and time.monotonic() - cached[0] < _TTL_SECONDS:
            return cached[1]

    try:
        import streamlit as st
        conf = st.secrets.get("supabase", {})
        project_url = str(conf.get("url") or "").rstrip("/")
        # Never issue server-side secret-bearing requests to an arbitrary URL.
        if not re.fullmatch(r"https://[a-z0-9-]+\.supabase\.co", project_url):
            return None
        pub_key = str(conf.get("publishable_key") or "")
        payload = json.dumps({"endpoint": endpoint, "params": request_params}).encode("utf-8")
        request = urllib.request.Request(
            project_url + "/functions/v1/dart-api-relay",
            data=payload,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "HYU-AI-Credit-DART-Relay/1.0",
                "apikey": pub_key,
                "x-dart-key": api_key,
            },
        )
        with urllib.request.urlopen(request, timeout=15) as resp:
            raw = resp.read(_MAX_BYTES + 1)
        if not 0 < len(raw) <= _MAX_BYTES:
            return None
        document = json.loads(raw)
        if not isinstance(document, dict) or "status" not in document:
            return None
        if document.get("status") == "000":
            with _LOCK:
                # Only cache official successfully fetched, public DART data.
                _CACHE[cache_key] = (time.monotonic(), raw)
            try:
                st.session_state["_dart_relay_success"] = True
            except Exception:
                pass
        return raw
    except (OSError, TimeoutError, ValueError, TypeError, KeyError):
        return None
    except Exception:
        # Absent Streamlit secret context, unsupported transports, etc.
        # Never leak credentials or raw provider responses to the UI.
        return None
