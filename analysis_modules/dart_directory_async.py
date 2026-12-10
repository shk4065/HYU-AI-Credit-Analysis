"""Single-flight, non-blocking Open DART company-directory lookup.

The corporation directory is public, but the API token is never persisted or
rendered. Only one process-local background download is admitted for the one
configured Streamlit API key. Users can interact while it is in progress.
A previous verified directory remains available during temporary outages.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import threading
import time

from analysis_modules.dart_api import corporation_codes, DartError

_TTL = 24 * 60 * 60
_STALE_LIMIT = 7 * 24 * 60 * 60
_FAILURE_COOLDOWN = 45
_LOCK = threading.Lock()
_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="dart-directory")
_CACHE = {}    # hashed key -> (monotonic timestamp, directory entries)
_PENDING = {}  # hashed key -> future
_FAILURES = {} # hashed key -> (monotonic timestamp, safe description)


def _key_digest(api_key):
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()


def directory_status(api_key):
    """Return (ready|loading|error, rows, safe_message) without waiting.

    The first call schedules a download and returns instantly. Subsequent
    calls reuse that future; successful data remains cached for 24 hours.
    Up to seven-day-old results may be used during transient API downtime,
    clearly labeled as cached records (company.json still verifies identity).
    """
    if not api_key:
        return "error", [], "DART 인증키가 설정되지 않았습니다."
    digest = _key_digest(api_key)
    now = time.monotonic()
    with _LOCK:
        stored = _CACHE.get(digest)
        # Retain the directory when refreshing; don't block the UI.
        if stored and now - stored[0] < _TTL:
            return "ready", stored[1], "공식 기업목록 캐시 사용"

        future = _PENDING.get(digest)
        if future is not None and future.done():
            _PENDING.pop(digest, None)
            try:
                rows = future.result()
                if not rows:
                    raise DartError("DART 기업목록이 비어 있어 다시 확인이 필요합니다.")
                _CACHE[digest] = (now, rows)
                _FAILURES.pop(digest, None)
                return "ready", rows, "공식 기업목록 새로 확인됨"
            except DartError as exc:
                _FAILURES[digest] = (now, str(exc))
            except Exception:
                _FAILURES[digest] = (now, "기업목록 서버에 일시적으로 연결하지 못했습니다.")
            future = None

        # Only use stale data for discovery. The selected corporation must
        # still be independently verified against official company.json.
        if stored and now - stored[0] < _STALE_LIMIT:
            if future is None and (
                digest not in _FAILURES or now - _FAILURES[digest][0] >= _FAILURE_COOLDOWN
            ):
                _PENDING[digest] = _EXECUTOR.submit(corporation_codes, api_key)
            return "ready", stored[1], "이전에 확인한 기업목록 사용 · 기업개황 재검증 필요"

        if future is not None:
            return "loading", [], "DART 기업목록을 백그라운드에서 조회 중입니다."
        failure = _FAILURES.get(digest)
        if failure and now - failure[0] < _FAILURE_COOLDOWN:
            return "error", [], failure[1]
        # Do not allow numerous stacked downloads from reruns or browsers.
        # The configured DART API token is shared by this deployment.
        if any(not task.done() for task in _PENDING.values()):
            return "loading", [], "다른 기업목록 갱신이 진행 중입니다."
        _PENDING[digest] = _EXECUTOR.submit(corporation_codes, api_key)
        return "loading", [], "DART 기업목록 조회를 시작했습니다."
