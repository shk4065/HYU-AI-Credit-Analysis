"""Dedicated binary-safe Open DART relay. No database, no user document storage."""
import hmac
import io
import os
import re
import ssl
import threading
import urllib.parse
import urllib.request
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LIMIT = 25_000_000
SLOTS = threading.BoundedSemaphore(4)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def download(receipt, key):
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.maximum_version = ssl.TLSVersion.TLSv1_2
    context.set_ciphers("AES128-GCM-SHA256:AES256-GCM-SHA384:ECDHE-RSA-AES128-GCM-SHA256")
    opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPSHandler(context=context))
    query = urllib.parse.urlencode({"crtfc_key": key, "rcept_no": receipt})
    for host in ("https://opendart.fss.or.kr/api/", "https://engopendart.fss.or.kr/engapi/"):
        try:
            req = urllib.request.Request(host + "document.xml?" + query,
                                         headers={"User-Agent": "HYU-Credit-DART-Relay/1.0"})
            with opener.open(req, timeout=12) as resp:
                raw = resp.read(LIMIT + 1)
            if 0 < len(raw) <= LIMIT and zipfile.is_zipfile(io.BytesIO(raw)):
                return raw
        except (OSError, ValueError):
            pass
    return None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        # Never log request headers or credentials.
        pass

    def send_bytes(self, status, data, mime="text/plain; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            return self.send_bytes(200, b"ok")
        match = re.fullmatch(r"/document/([0-9]{14})", self.path)
        if not match:
            return self.send_bytes(404, b"not found")
        key = os.environ.get("DART_API_KEY", "").strip()
        token = os.environ.get("DART_DOCUMENT_RELAY_TOKEN", "").strip()
        if not token and key:
            token = hmac.new(key.encode(), b"HYU-DART-RELAY-AUTH-v1", "sha256").hexdigest()
        if len(token) < 32 or not re.fullmatch(r"[A-Za-z0-9]{32,64}", key):
            return self.send_bytes(503, b"not configured")
        auth = self.headers.get("Authorization", "")
        if not hmac.compare_digest(auth.encode(), ("Bearer " + token).encode()):
            return self.send_bytes(401, b"unauthorized")
        if not SLOTS.acquire(blocking=False):
            return self.send_bytes(503, b"busy")
        try:
            raw = download(match.group(1), key)
            if raw is None:
                return self.send_bytes(502, b"official ZIP unavailable")
            return self.send_bytes(200, raw, "application/zip")
        finally:
            SLOTS.release()


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "10000"))), Handler).serve_forever()
