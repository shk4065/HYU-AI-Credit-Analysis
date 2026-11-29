#!/usr/bin/env python3
"""Fail CI when high-confidence credentials or sensitive local files are tracked.

This is a preventive scanner for the CURRENT git index. It is not a substitute
for whole-history audits, human privacy review, or GitHub secret scanning.
No matching secret values are printed to logs.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

EXCLUDED_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".xlsx", ".zip", ".gz"}
SENSITIVE_NAMES = (
    re.compile(r"(^|/)\.env(?:\..*)?$", re.I),
    re.compile(r"(^|/)\.streamlit/secrets\.toml$", re.I),
    re.compile(r"(^|/)(?:service[-_]?account|credentials)(?:\.[^/]*)?\.json$", re.I),
    re.compile(r"\.(?:pem|p12|pfx|key)$", re.I),
    re.compile(r"(^|/)(?:uploads|private|customer_uploads|exports)/", re.I),
)
SECRET_PATTERNS = {
    "private key": re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----"),
    "Google API key": re.compile(r"AIza[0-9A-Za-z_-]{30,}"),
    "OpenAI-like token": re.compile(r"sk-(?:proj-)?[A-Za-z0-9_-]{20,}"),
    "Supabase secret key": re.compile(r"sb_secret_[A-Za-z0-9_-]{12,}"),
    "GitHub token": re.compile(r"(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"),
    "JWT": re.compile(r"eyJ[A-Za-z0-9_-]{18,}\.eyJ[A-Za-z0-9_-]{18,}\.[A-Za-z0-9_-]{8,}"),
}
EXAMPLES = ("YOUR_", "EXAMPLE_", "PLACEHOLDER_", "REDACTED", "FAKE_", "TEST_")

def tracked_paths() -> list[str]:
    result = subprocess.run(["git", "ls-files", "-z"], capture_output=True, check=True)
    return [p.decode("utf-8", errors="replace") for p in result.stdout.split(b"\0") if p]

def main() -> int:
    problems: list[str] = []
    for name in tracked_paths():
        if any(pattern.search(name) for pattern in SENSITIVE_NAMES):
            problems.append(f"{name}: tracked sensitive filename")
        path = Path(name)
        if path.suffix.lower() in EXCLUDED_SUFFIXES or not path.is_file():
            continue
        try:
            data = path.read_bytes()
            if b"\0" in data[:4096] or len(data) > 1_000_000:
                continue
            text = data.decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for label, pattern in SECRET_PATTERNS.items():
            for hit in pattern.finditer(text):
                value = hit.group(0)
                if any(marker in value.upper() for marker in EXAMPLES):
                    continue
                line = text.count("\n", 0, hit.start()) + 1
                problems.append(f"{name}:{line}: possible {label} (value suppressed)")
    if problems:
        print("PUBLICATION SECURITY CHECK FAILED:")
        for problem in problems:
            print(" -", problem)
        print("If a real secret was committed, rotate it and audit git history before publication.")
        return 1
    print("Current tracked files: no high-confidence credentials or sensitive local filenames detected.")
    print("IMPORTANT: git history, real-person names, and non-token confidential text require separate review.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
