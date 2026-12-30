#!/usr/bin/env python3
"""Tests for serve.py static allowlist, CORS, landing page, cache and rate limit."""
import http.client
import json
import os
import sys
import tempfile
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import serve  # noqa: E402


class ServeHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._saved = dict(serve._state)
        serve._state["landing"] = "personal"
        serve._state["credentials"] = None
        serve._state["public"] = False
        cls.httpd = serve.LocalHTTPServer(("127.0.0.1", 0), serve.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=5)
        serve._state.clear()
        serve._state.update(cls._saved)

    def request(self, method, path):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request(method, path)
            resp = conn.getresponse()
            body = resp.read()
            headers = {k.lower(): v for k, v in resp.getheaders()}
            return resp.status, headers, body
        finally:
            conn.close()

    def test_root_serves_personal_landing(self):
        status, headers, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers.get("content-type", ""))
        self.assertIn(b'id="uid-input"', body)
        self.assertIn(b"api-config.js", body)

    def test_public_pages_and_data_reachable(self):
        for path in ("/index.html", "/personal.html", "/personal-en.html", "/styles.css", "/personal.js",
                     "/app.js", "/api-config.js", "/data/recommend.json"):
            status, headers, _ = self.request("GET", path)
            self.assertEqual(status, 200, path)
            self.assertEqual(headers.get("cache-control"), "no-store")

    def test_personal_en_redirect_preserves_uid_and_sets_lang(self):
        status, _, body = self.request("GET", "/personal-en.html?uid=villkiss520")
        self.assertEqual(status, 200)
        text = body.decode("utf-8")
        self.assertIn("lang", text)
        self.assertIn("params.set('lang', 'en')", text)
        self.assertIn('href="personal.html?lang=en"', text)

    def test_personal_html_has_lang_switch_and_i18n_markers(self):
        status, _, body = self.request("GET", "/personal.html")
        self.assertEqual(status, 200)
        text = body.decode("utf-8")
        self.assertIn('data-lang-btn="en"', text)
        self.assertIn('data-i18n="thMap"', text)

    def test_sensitive_and_source_files_blocked(self):
        # config.example.json and serve.py exist on disk; they must NOT be served.
        for path in (
            "/config.json",
            "/config.example.json",
            "/serve.py",
            "/README.md",
            "/LICENSE",
            "/.git/config",
            "/.gitignore",
            "/scripts/build_dataset.py",
            "/scripts/personal_analysis.py",
            "/tests/test_serve.py",
            "/data/secret.json",
            "/../config.json",
            "/%2e%2e/config.json",
            "/%2e%2e/%2e%2e/windows/win.ini",
        ):
            status, _, body = self.request("GET", path)
            self.assertEqual(status, 404, path)
            self.assertNotIn(b"clientSecret", body)
            status_head, _, _ = self.request("HEAD", path)
            self.assertEqual(status_head, 404, path)

    def test_health_and_cors_preflight(self):
        status, headers, body = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertTrue(data["ok"])
        self.assertTrue(data["personal"])
        self.assertIn("credentials", data)
        self.assertIn("dataset", data)
        self.assertGreater(data["dataset"].get("items", 0), 0)
        self.assertIn("dataSync", data)
        self.assertEqual(headers.get("access-control-allow-origin"), "*")

        status, headers, _ = self.request("OPTIONS", "/api/analyze")
        self.assertEqual(status, 204)
        self.assertEqual(headers.get("access-control-allow-origin"), "*")
        self.assertIn("GET", headers.get("access-control-allow-methods", ""))

    def test_rate_limit_applies_to_proxy_path(self):
        """A credential-less deployment must not bypass the limit.

        Without credentials /api/analyze proxies to the hosted public
        service; the limit has to be enforced on that path too, otherwise a
        local server becomes an unlimited amplifier against it.
        """
        saved = dict(serve._state)
        calls = []
        orig_proxy = serve.proxy_analyze
        limit = serve.RATE_LIMIT
        try:
            serve._state["public"] = True
            serve._state["credentials"] = None
            serve._state["rate_hits"].clear()
            serve._state["slots"] = threading.BoundedSemaphore(4)
            serve.RATE_LIMIT = 2

            def fake_proxy(term, refresh=False):
                calls.append(term)
                return {"ok": True, "profile": {}, "recommendations": []}

            serve.proxy_analyze = fake_proxy
            for i in range(2):
                status, _, _ = self.request("GET", f"/api/analyze?uid=user{i}")
                self.assertEqual(status, 200)
            status, _, _ = self.request("GET", "/api/analyze?uid=user3")
            self.assertEqual(status, 429)
            self.assertEqual(len(calls), 2, "第三次请求不应到达上游")
        finally:
            serve.proxy_analyze = orig_proxy
            serve.RATE_LIMIT = limit
            serve._state.clear()
            serve._state.update(saved)
            serve._state["rate_hits"].clear()


class AnalyzeCacheAndRateLimitTests(unittest.TestCase):
    def setUp(self):
        self._saved = dict(serve._state)
        serve._state["credentials"] = ("id", "secret")
        serve._state["cache"] = {}
        serve._state["rate_hits"].clear()
        serve._state["public"] = False
        serve._state["lock"] = threading.Lock()
        serve._state["slots"] = threading.BoundedSemaphore(4)
        self.calls = []

        orig_get_token = serve.get_token
        orig_fetch_api = serve.fetch_api
        orig_analyze = serve.personal_analysis.analyze

        def fake_get_token(cid, csec):
            return "token"

        def fake_fetch_api(token, path):
            self.calls.append(path)
            if path.startswith("/users/") and path.endswith("/taiko"):
                return {"id": 12345, "username": "tester"}
            return []

        def fake_analyze(user, scores, items, meta):
            return {"ok": True, "profile": {"username": user["username"]}, "calls": len(self.calls)}

        serve.get_token = fake_get_token
        serve.fetch_api = fake_fetch_api
        serve.personal_analysis.analyze = fake_analyze
        self._restore = (orig_get_token, orig_fetch_api, orig_analyze)

    def tearDown(self):
        serve.get_token, serve.fetch_api, serve.personal_analysis.analyze = self._restore
        serve._state.clear()
        serve._state.update(self._saved)

    def test_cache_hit_avoids_refetch_and_refresh_bypasses(self):
        first = serve.analyze_user("Tester")
        second = serve.analyze_user("tester")  # case-insensitive cache key
        self.assertEqual(first["calls"], second["calls"])
        self.assertEqual(len(self.calls), 2)  # profile + best scores once

        refreshed = serve.analyze_user("tester", refresh=True)
        self.assertGreater(refreshed["calls"], first["calls"])
        self.assertEqual(len(self.calls), 4)

    def test_missing_credentials_raises_503(self):
        serve._state["credentials"] = None
        with self.assertRaises(serve.ApiError) as ctx:
            serve.analyze_user("tester")
        self.assertEqual(ctx.exception.status, 503)

    def test_proxy_analyze_uses_sharecode_and_parses_errors(self):
        import io
        import urllib.error

        calls = []

        class FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps({"ok": True, "profile": {"username": "tester"}}).encode()

        orig_env_api = os.environ.get("TAIKO_PUBLIC_API")
        orig_env_code = os.environ.get("TAIKO_PUBLIC_SHARECODE")
        os.environ["TAIKO_PUBLIC_API"] = "https://example.invalid/"
        os.environ["TAIKO_PUBLIC_SHARECODE"] = "abc123"
        orig_open = serve.urllib.request.urlopen
        try:
            def fake_open(req, timeout=0):
                calls.append(req.full_url)
                return FakeResp()

            serve.urllib.request.urlopen = fake_open
            out = serve.proxy_analyze("tester")
            self.assertTrue(out["ok"])
            self.assertIn("sharecode=abc123", calls[0])
            self.assertIn("uid=tester", calls[0])

            def raise_404(req, timeout=0):
                raise urllib.error.HTTPError(
                    req.full_url, 404, "Not Found", {},
                    io.BytesIO('{"ok": false, "error": "找不到 osu! 用户"}'.encode("utf-8")),
                )

            serve.urllib.request.urlopen = raise_404
            with self.assertRaises(serve.ApiError) as ctx:
                serve.proxy_analyze("nobody")
            self.assertEqual(ctx.exception.status, 404)
            self.assertEqual(ctx.exception.message, "找不到 osu! 用户")
        finally:
            serve.urllib.request.urlopen = orig_open
            if orig_env_api is None:
                os.environ.pop("TAIKO_PUBLIC_API", None)
            else:
                os.environ["TAIKO_PUBLIC_API"] = orig_env_api
            if orig_env_code is None:
                os.environ.pop("TAIKO_PUBLIC_SHARECODE", None)
            else:
                os.environ["TAIKO_PUBLIC_SHARECODE"] = orig_env_code

    def test_public_rate_limit_returns_429(self):
        # The limit is enforced by enforce_rate_limit(), which the request
        # handler calls for both code paths before dispatching.
        serve._state["public"] = True
        limit = serve.RATE_LIMIT
        try:
            serve.RATE_LIMIT = 3
            for _ in range(3):
                serve.enforce_rate_limit("1.2.3.4")
                serve._state["slots"].release()
            with self.assertRaises(serve.ApiError) as ctx:
                serve.enforce_rate_limit("1.2.3.4")
            self.assertEqual(ctx.exception.status, 429)
            # A different IP is unaffected
            acquired = serve.enforce_rate_limit("5.6.7.8")
            self.assertTrue(acquired)
            serve._state["slots"].release()
        finally:
            serve.RATE_LIMIT = limit
            serve._state["rate_hits"].clear()


class DatasetSyncTests(unittest.TestCase):
    """Auto-sync of data/recommend.json from GitHub Pages / raw GitHub."""

    URL_A = "https://example.invalid/first/recommend.json"
    URL_B = "https://example.invalid/second/recommend.json"

    def setUp(self):
        self._saved = dict(serve._state)
        serve._state["dataset_meta"] = {}
        serve._state["dataset"] = None
        serve._state["dataset_sig"] = None
        serve._state["data_sync"] = {
            "lastResult": "never", "lastError": None, "lastAttempt": None,
            "lastSuccess": None, "sourceUrl": None,
        }
        self._tmp = tempfile.TemporaryDirectory()
        self._env_saved = {k: os.environ.get(k) for k in (
            "TAIKO_DATA_CACHE_DIR", "TAIKO_DATA_SYNC", "TAIKO_DATA_SYNC_URLS")}
        os.environ["TAIKO_DATA_CACHE_DIR"] = os.path.join(self._tmp.name, "cache")
        os.environ.pop("TAIKO_DATA_SYNC", None)
        os.environ.pop("TAIKO_DATA_SYNC_URLS", None)
        self._orig_fetch = serve._fetch_dataset_bytes
        self.fetch_calls = []

    def tearDown(self):
        serve._fetch_dataset_bytes = self._orig_fetch
        for key, value in self._env_saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self._tmp.cleanup()
        serve._state.clear()
        serve._state.update(self._saved)

    @staticmethod
    def make_dataset(generated_at):
        mods_list = [["NM"], ["HD"], ["HR"], ["DT"],
                     ["HD", "HR"], ["HD", "DT"], ["HR", "DT"], ["HD", "HR", "DT"]]
        items = []
        for mods in mods_list:
            length = 120
            net_pp = 100.0
            play_sec = max(60.0, length / (1.5 if "DT" in mods else 1.0))
            items.append({
                "id": 12345, "title": "Test Song", "star": 3.5, "mods": mods,
                "lengthSec": length, "gameMode": 1, "passRate": 0.5,
                "netPP": net_pp, "ppPerHour": round(net_pp * 3600.0 / play_sec, 1),
                "note": "public", "url": "https://osu.ppy.sh/beatmaps/12345",
                "od": 5.0, "totalHits": 300, "monoStamina": 0.5,
            })
        return {"generatedAt": generated_at, "notice": "test snapshot", "items": items}

    def cache_path(self):
        return os.path.join(os.environ["TAIKO_DATA_CACHE_DIR"], "recommend.json")

    def install_fetch(self, responses):
        def fake_fetch(url, timeout):
            self.fetch_calls.append((url, timeout))
            value = responses[url]
            if isinstance(value, Exception):
                raise value
            return value
        serve._fetch_dataset_bytes = fake_fetch

    def test_sync_updates_cache_and_dataset_path_prefers_newer_snapshot(self):
        payload = self.make_dataset("2099-01-01")
        raw = json.dumps(payload).encode("utf-8")
        self.install_fetch({self.URL_A: raw})

        result = serve.sync_dataset(timeout=2, urls=[self.URL_A])
        self.assertEqual(result["result"], "updated")
        self.assertEqual(result["generatedAt"], "2099-01-01")
        self.assertEqual(result["items"], 8)
        with open(self.cache_path(), "rb") as fd:
            self.assertEqual(fd.read(), raw)

        self.assertEqual(os.path.abspath(serve.dataset_path()), os.path.abspath(self.cache_path()))
        self.assertEqual(serve.dataset_source(), "cache")
        self.assertEqual(serve.load_dataset()["generatedAt"], "2099-01-01")
        self.assertEqual(serve._state["data_sync"]["lastResult"], "updated")
        self.assertEqual(serve._state["data_sync"]["sourceUrl"], self.URL_A)

    def test_second_sync_is_unchanged_and_identical_bundled_data_is_not_rewritten(self):
        raw = json.dumps(self.make_dataset("2099-02-02")).encode("utf-8")
        self.install_fetch({self.URL_A: raw})
        self.assertEqual(serve.sync_dataset(timeout=2, urls=[self.URL_A])["result"], "updated")
        again = serve.sync_dataset(timeout=2, urls=[self.URL_A])
        self.assertEqual(again["result"], "unchanged")

        # Remote bytes identical to the already-bundled snapshot -> no cache write.
        os.remove(self.cache_path())
        serve._state["dataset_meta"] = {}
        bundle_path = os.path.join(serve.BUNDLE_DIR, "data", "recommend.json")
        with open(bundle_path, "rb") as fd:
            bundle_raw = fd.read()
        self.install_fetch({self.URL_B: bundle_raw})
        result = serve.sync_dataset(timeout=2, urls=[self.URL_B])
        self.assertEqual(result["result"], "unchanged")
        self.assertFalse(os.path.exists(self.cache_path()))

    def test_invalid_or_older_snapshot_is_rejected(self):
        good = self.make_dataset("2099-03-03")
        invalid_json = b"{not json"
        missing_field = json.loads(json.dumps(good))
        del missing_field["items"][0]["od"]
        invalid_schema = json.dumps(missing_field).encode("utf-8")
        older = json.dumps(self.make_dataset("2020-01-01")).encode("utf-8")

        for name, raw, needle in (
            ("invalid_json", invalid_json, "invalid JSON"),
            ("invalid_schema", invalid_schema, "invalid dataset"),
            ("older", older, "older than"),
        ):
            self.install_fetch({self.URL_A: raw})
            result = serve.sync_dataset(timeout=1, urls=[self.URL_A])
            self.assertEqual(result["result"], "failed", name)
            self.assertIn(needle, result["error"], name)
            self.assertFalse(os.path.exists(self.cache_path()), name)
            # Existing bundled dataset still loads normally.
            self.assertNotEqual(serve.load_dataset()["generatedAt"], "2020-01-01", name)

    def test_falls_back_to_second_url_when_first_fails(self):
        raw = json.dumps(self.make_dataset("2099-04-04")).encode("utf-8")
        self.install_fetch({self.URL_A: OSError("boom"), self.URL_B: raw})
        result = serve.sync_dataset(timeout=2, urls=[self.URL_A, self.URL_B])
        self.assertEqual(result["result"], "updated")
        self.assertEqual(result["url"], self.URL_B)
        self.assertEqual([call[0] for call in self.fetch_calls], [self.URL_A, self.URL_B])
        self.assertTrue(os.path.isfile(self.cache_path()))

    def test_total_timeout_budget_is_respected(self):
        import time as _time
        called = []

        def slow_fetch(url, timeout):
            called.append((url, timeout))
            _time.sleep(0.55)
            raise OSError("connection refused")

        serve._fetch_dataset_bytes = slow_fetch
        started = _time.monotonic()
        result = serve.sync_dataset(timeout=0.7, urls=[self.URL_A, self.URL_B, "https://x.invalid/3"])
        elapsed = _time.monotonic() - started
        self.assertEqual(result["result"], "failed")
        self.assertEqual(len(called), 1, "剩余预算不足 0.2s 时不应继续尝试后续源")
        self.assertLess(elapsed, 1.2)

    def test_sync_can_be_disabled_and_failure_keeps_offline_snapshot(self):
        os.environ["TAIKO_DATA_SYNC"] = "0"
        self.install_fetch({self.URL_A: json.dumps(self.make_dataset("2099-05-05")).encode("utf-8")})
        disabled = serve.sync_dataset(timeout=1, urls=[self.URL_A])
        self.assertEqual(disabled["result"], "disabled")
        self.assertEqual(self.fetch_calls, [])

        os.environ.pop("TAIKO_DATA_SYNC", None)
        self.install_fetch({self.URL_A: ConnectionRefusedError("offline")})
        failed = serve.sync_dataset(timeout=1, urls=[self.URL_A])
        self.assertEqual(failed["result"], "failed")
        self.assertFalse(os.path.exists(self.cache_path()))
        # Offline fallback: the bundled dataset is still served.
        self.assertIn("items", serve.load_dataset())
        self.assertIn(serve.dataset_source(), ("external", "bundled"))

    def test_corrupt_cache_is_ignored(self):
        os.makedirs(os.path.dirname(self.cache_path()), exist_ok=True)
        with open(self.cache_path(), "wb") as fd:
            fd.write(b'{"generatedAt": "2099-01-01", "items": ')
        self.install_fetch({self.URL_A: OSError("offline")})
        self.assertEqual(serve.sync_dataset(timeout=1, urls=[self.URL_A])["result"], "failed")
        self.assertNotEqual(os.path.abspath(serve.dataset_path()), os.path.abspath(self.cache_path()))
        self.assertIn("items", serve.load_dataset())


if __name__ == "__main__":
    unittest.main()
