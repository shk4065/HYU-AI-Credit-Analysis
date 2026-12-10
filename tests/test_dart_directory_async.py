"""Deterministic tests for bounded, reusable background DART directory."""
from concurrent.futures import Future
from unittest import TestCase
from unittest.mock import patch

from analysis_modules import dart_directory_async as mod
from analysis_modules.dart_api import DartError


class FakePool:
    def __init__(self):
        self.jobs = []

    def submit(self, fn, *args):
        future = Future()
        self.jobs.append((fn, args, future))
        return future


class DirectoryAsyncTests(TestCase):
    def setUp(self):
        with mod._LOCK:
            mod._CACHE.clear()
            mod._PENDING.clear()
            mod._FAILURES.clear()
        self.pool = FakePool()
        self.patch = patch.object(mod, "_EXECUTOR", self.pool)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()

    def test_one_download_even_when_many_sessions_poll(self):
        for _ in range(10):
            status, rows, _ = mod.directory_status("fake-key")
            self.assertEqual(status, "loading")
            self.assertFalse(rows)
        self.assertEqual(len(self.pool.jobs), 1)
        self.assertEqual(self.pool.jobs[0][1], ("fake-key",))
        self.pool.jobs[0][2].set_result([{"corp_code":"00126380", "corp_name":"삼성전자", "stock_code":"005930"}])
        status, rows, _ = mod.directory_status("fake-key")
        self.assertEqual(status, "ready")
        self.assertEqual(rows[0]["corp_name"], "삼성전자")
        self.assertEqual(len(self.pool.jobs), 1)

    def test_failed_download_has_cooldown_without_retries(self):
        self.assertEqual(mod.directory_status("fake-key")[0], "loading")
        self.pool.jobs[0][2].set_exception(DartError("DART 서버 연결 시간이 초과되었습니다."))
        state, rows, reason = mod.directory_status("fake-key")
        self.assertEqual(state, "error")
        self.assertIn("초과", reason)
        self.assertEqual(mod.directory_status("fake-key")[0], "error")
        self.assertEqual(len(self.pool.jobs), 1)

    def test_stale_verified_directory_is_kept_when_refresh_fails(self):
        digest = mod._key_digest("fake-key")
        with mod._LOCK:
            mod._CACHE[digest] = (mod.time.monotonic() - 90000, [{"corp_name": "기존기업", "corp_code": "00000001", "stock_code": ""}])
        status, rows, reason = mod.directory_status("fake-key")
        self.assertEqual(status, "ready")
        self.assertEqual(rows[0]["corp_name"], "기존기업")
        self.assertIn("이전에 확인한", reason)
        self.assertEqual(len(self.pool.jobs), 1)
        self.pool.jobs[0][2].set_exception(DartError("일시적 서버 오류"))
        status, rows, _ = mod.directory_status("fake-key")
        self.assertEqual(status, "ready")
        self.assertEqual(rows[0]["corp_code"], "00000001")
        self.assertEqual(len(self.pool.jobs), 1)

    def test_no_key_is_not_sent_or_cached(self):
        state, rows, reason = mod.directory_status("")
        self.assertEqual(state, "error")
        self.assertEqual(rows, [])
        self.assertFalse(self.pool.jobs)
        self.assertNotIn("fake-key", reason)


if __name__ == "__main__":
    import unittest
    unittest.main()
