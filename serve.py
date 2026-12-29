#!/usr/bin/env python3
"""Local / hosted server + personal analysis API for taiko-recommender.

Serves an allowlist of static pages/assets plus two small JSON endpoints:

    GET /api/health
        -> {"ok": true, "personal": true, "credentials": true, "mode": ...}
    GET /api/analyze?uid=<username or id>[&refresh=1]
        Fetches the player's public taiko profile + top-100 scores through the
        osu! API v2 (client credentials) and returns personalized PP
        recommendations computed from data/recommend.json.

Security: only files listed in ALLOWED_STATIC are ever served over HTTP, so
config.json, Python sources, tests and dotfiles can never be downloaded.

Credentials are read from a --secret JSON file, the local environment
(OSU_CLIENT_ID / OSU_CLIENT_SECRET), or config.json next to the program; they
are never served over HTTP or returned by the API. When a visitor opens the page
without local credentials, personal.js falls back to the hosted public API
configured in api-config.js.

Usage:
    python serve.py                               # static (+ API if env vars set)
    python serve.py --secret D:/path/config.json  # read credentials from file
    python serve.py --port 9000                   # custom port
    python serve.py --no-open                     # do not open the browser
"""
import argparse
import collections
import functools
import http.server
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
IS_FROZEN = bool(getattr(sys, "frozen", False))
# PyInstaller onefile: embedded static assets live in sys._MEIPASS, while
# user-editable files (config.json, data/recommend.json) sit next to the exe.
BUNDLE_DIR = getattr(sys, "_MEIPASS", ROOT) if IS_FROZEN else ROOT
APP_DIR = os.path.dirname(os.path.abspath(sys.executable)) if IS_FROZEN else ROOT
SCRIPTS = os.path.join(ROOT, "scripts")
if SCRIPTS not in sys.path and not IS_FROZEN:
    sys.path.insert(0, SCRIPTS)

import personal_analysis  # noqa: E402

API = "https://osu.ppy.sh/api/v2"
TOKEN_URL = "https://osu.ppy.sh/oauth/token"

# Only these files are ever served over HTTP. Credentials (config.json), Python
# sources, tests and dotfiles are never reachable even if placed next to the app.
ALLOWED_STATIC = {
    "index.html",
    "personal.html",
    "personal-en.html",
    "styles.css",
    "app.js",
    "personal.js",
    "api-config.js",
    "data/recommend.json",
}
STATIC_TYPES = {
    "index.html": "text/html; charset=utf-8",
    "personal.html": "text/html; charset=utf-8",
    "personal-en.html": "text/html; charset=utf-8",
    "styles.css": "text/css; charset=utf-8",
    "app.js": "application/javascript; charset=utf-8",
    "personal.js": "application/javascript; charset=utf-8",
    "api-config.js": "application/javascript; charset=utf-8",
}
CACHE_TTL = int(os.environ.get("TAIKO_CACHE_TTL", "600"))
RATE_WINDOW = 60
RATE_LIMIT = int(os.environ.get("TAIKO_RATE_LIMIT", "30"))

_state = {
    "credentials": None,
    "token": None,
    "token_expires": 0.0,
    "dataset_mtime": None,
    "dataset": None,
    "landing": "personal" if IS_FROZEN else "index",
    "public": os.environ.get("TAIKO_PUBLIC") == "1",
    "cache": {},
    "rate_hits": collections.defaultdict(collections.deque),
    "lock": threading.Lock(),
    "slots": threading.BoundedSemaphore(int(os.environ.get("TAIKO_MAX_CONCURRENCY", "4"))),
}


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def default_secret_file():
    """Auto-discovered config.json next to the program (or repository root)."""
    candidate = os.path.join(APP_DIR, "config.json")
    return candidate if os.path.isfile(candidate) else None


def dataset_path():
    """Path to data/recommend.json; an external copy next to the program wins."""
    external = os.path.join(APP_DIR, "data", "recommend.json")
    if os.path.isfile(external):
        return external
    return os.path.join(BUNDLE_DIR, "data", "recommend.json")


def load_credentials(secret_path=None):
    """Return (client_id, client_secret) or None when not configured."""
    if secret_path:
        with open(secret_path, encoding="utf-8") as fd:
            raw = json.load(fd)
        if not isinstance(raw, dict):
            raise ValueError("credential file is not a JSON object")
        cid = (raw.get("clientId") or raw.get("client_id") or raw.get("OSU_CLIENT_ID")
               or raw.get("osu_client_id"))
        csec = (raw.get("clientSecret") or raw.get("client_secret") or raw.get("OSU_CLIENT_SECRET")
                or raw.get("osu_client_secret"))
        if not cid or not csec:
            return None
        return str(cid), str(csec)
    cid = os.environ.get("OSU_CLIENT_ID")
    csec = os.environ.get("OSU_CLIENT_SECRET")
    if cid and csec:
        return cid, csec
    return None


def _http_json(url, headers=None, data=None, timeout=30):
    request = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", "replace")[:200]
        except Exception:  # noqa: BLE001
            pass
        raise ApiError(exc.code, f"osu! API HTTP {exc.code}: {body}".strip())
    except urllib.error.URLError as exc:
        raise ApiError(502, f"无法连接 osu! API: {exc.reason}")


def get_token(client_id, client_secret):
    if _state["token"] and time.time() < _state["token_expires"] - 60:
        return _state["token"]
    payload = urllib.parse.urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "grant_type": "client_credentials",
        "scope": "public",
    }).encode()
    data = _http_json(
        TOKEN_URL,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        data=payload,
    )
    _state["token"] = data["access_token"]
    _state["token_expires"] = time.time() + float(data.get("expires_in") or 3600)
    return _state["token"]


def fetch_api(token, path):
    return _http_json(
        API + path,
        headers={"Authorization": "Bearer " + token, "Accept": "application/json"},
    )


def load_dataset():
    """Load data/recommend.json, re-reading it when the file changes on disk."""
    path = dataset_path()
    mtime = os.path.getmtime(path)
    if _state["dataset"] is None or _state["dataset_mtime"] != mtime:
        with open(path, encoding="utf-8") as fd:
            _state["dataset"] = json.load(fd)
        _state["dataset_mtime"] = mtime
    return _state["dataset"]


def enforce_rate_limit(client_ip):
    """Apply the public-mode per-IP rate limit. Returns an acquired slot.

    Called by the request handler for both code paths (local computation and
    upstream proxying) so a credential-less deployment cannot be used to
    amplify traffic against the hosted public service.
    """
    if not _state["public"]:
        return False
    now = time.time()
    with _state["lock"]:
        bucket = _state["rate_hits"][client_ip or "-"]
        while bucket and now - bucket[0] > RATE_WINDOW:
            bucket.popleft()
        if len(bucket) >= RATE_LIMIT:
            raise ApiError(429, f"查询太频繁了，每分钟最多查询 {RATE_LIMIT} 次，请稍后再试。")
        bucket.append(now)
    if not _state["slots"].acquire(blocking=False):
        raise ApiError(429, "当前查询人数较多，请几秒钟后再试。")
    return True


def analyze_user(term, refresh=False, client_ip=None):
    """Run the personal analysis for an osu! username or numeric id.

    Results are cached in memory (CACHE_TTL seconds, keyed by term + dataset
    mtime). The per-IP rate limit and the global concurrency slot are applied
    by the caller (see enforce_rate_limit) so the upstream-proxy path is
    protected as well.
    """
    term = str(term).strip()
    if not term:
        raise ApiError(400, "缺少 uid 参数（osu! 用户名或 ID）")
    if len(term) > 64:
        raise ApiError(400, "用户名或 ID 过长")
    if not _state["credentials"]:
        raise ApiError(
            503,
            "分析服务暂未配置 osu! API 凭据"
            + ("" if _state["public"] else "（本地服务请用 --secret <config.json> 或设置 OSU_CLIENT_ID / OSU_CLIENT_SECRET）"),
        )

    mtime = os.path.getmtime(dataset_path())
    cache_key = (term.lower(), mtime)
    now = time.time()
    if not refresh:
        with _state["lock"]:
            hit = _state["cache"].get(cache_key)
            if hit and hit[0] > now:
                return hit[1]

    result = _compute_personal_result(term, refresh=refresh)
    return result


def _compute_personal_result(term, refresh=False):
    """Fetch the player's public data and compute the personalized result.

    Assumes the caller already applied the rate limit and holds a concurrency
    slot. The result is written to the in-memory cache for CACHE_TTL seconds.
    """
    token = get_token(*_state["credentials"])
    quoted = urllib.parse.quote(term, safe="")
    try:
        user = fetch_api(token, f"/users/{quoted}/taiko")
    except ApiError as exc:
        if exc.status == 404:
            raise ApiError(404, f"找不到 osu! 用户「{term}」（或该用户没有 taiko 资料）")
        raise
    uid = user.get("id")
    scores = fetch_api(token, f"/users/{uid}/scores/best?mode=taiko&limit=100")
    dataset = load_dataset()
    items = dataset.get("items") or []
    meta = {
        "generatedAt": dataset.get("generatedAt"),
        "itemCount": len(items),
        "mapCount": len({item.get("id") for item in items}),
    }
    result = personal_analysis.analyze(user, scores, items, meta)

    if CACHE_TTL > 0:
        mtime = os.path.getmtime(dataset_path())
        cache_key = (term.lower(), mtime)
        with _state["lock"]:
            if len(_state["cache"]) > 512:
                for k in [k for k, v in _state["cache"].items() if v[0] <= time.time()]:
                    _state["cache"].pop(k, None)
            _state["cache"][cache_key] = (time.time() + CACHE_TTL, result)
    return result


def public_upstream():
    """Return (base_url, sharecode) of the hosted API for zero-config fallback.

    Reads TAIKO_PUBLIC_API / TAIKO_PUBLIC_SHARECODE from env first, else parses
    api-config.js. When a local server has no credentials of its own, it proxies
    /api/analyze to this upstream so local pages work out of the box too.
    """
    base = os.environ.get("TAIKO_PUBLIC_API", "").strip().rstrip("/")
    code = os.environ.get("TAIKO_PUBLIC_SHARECODE", "").strip()
    cfg = os.path.join(BUNDLE_DIR, "api-config.js")
    if (not base or not code) and os.path.isfile(cfg):
        try:
            with open(cfg, encoding="utf-8") as fd:
                text = fd.read()
            if not base:
                m = re.search(r'TAIKO_PUBLIC_API\s*=\s*["\']([^"\']+)["\']', text)
                if m:
                    base = m.group(1).strip().rstrip("/")
            if not code:
                m = re.search(r'TAIKO_PUBLIC_SHARECODE\s*=\s*["\']([^"\']*)["\']', text)
                if m:
                    code = m.group(1).strip()
        except OSError:
            pass
    return (base, code) if base else ("", "")


def proxy_analyze(term, refresh=False):
    base, code = public_upstream()
    if not base:
        raise ApiError(
            503,
            "本地未配置凭据且未配置在线分析服务（本地可加 --secret <config.json> 或设置环境变量）",
        )
    params = {"uid": term}
    if refresh:
        params["refresh"] = "1"
    if code:
        params["sharecode"] = code
    url = f"{base}/api/analyze?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        try:
            body = json.loads(raw)
            msg = body.get("error") or raw[:200]
        except (ValueError, AttributeError):
            msg = raw[:200]
        raise ApiError(exc.code, str(msg or f"在线分析服务 HTTP {exc.code}"))
    except urllib.error.URLError as exc:
        raise ApiError(502, f"暂时连不上在线分析服务：{exc.reason}")
    if not isinstance(data, dict) or data.get("ok") is False:
        raise ApiError(502, str((data or {}).get("error") if isinstance(data, dict) else "在线分析服务返回格式异常"))
    return data


class LocalHTTPServer(http.server.ThreadingHTTPServer):
    # On Windows SO_REUSEADDR lets a second socket bind a port that is already
    # in use, which would defeat the "port busy -> try next one" loop below.
    allow_reuse_address = os.name != "nt"


class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        # Local preview should always reflect the current data/recommend.json.
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):  # noqa: N802 (http.server API)
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, HEAD, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Access-Control-Max-Age", "86400")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _serve_static(self, path, only_head=False):
        rel = urllib.parse.unquote(path).lstrip("/")
        if not rel:
            rel = f"{_state['landing']}.html"
        if rel == "favicon.ico":
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if rel not in ALLOWED_STATIC:
            self.send_error(404, "Not found")
            return
        if rel == "data/recommend.json":
            self._send_dataset_headers(only_head=only_head)
            return
        full = os.path.join(BUNDLE_DIR, rel)
        try:
            with open(full, "rb") as fd:
                body = fd.read()
        except OSError:
            self.send_error(404, "Not found")
            return
        self.send_response(200)
        self.send_header("Content-Type", STATIC_TYPES[rel])
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if not only_head:
            self.wfile.write(body)

    def do_GET(self):  # noqa: N802 (http.server API)
        parsed = urllib.parse.urlsplit(self.path)
        if parsed.path == "/api/health":
            self._send_json(200, {
                "ok": True,
                "personal": True,
                "service": "taiko-recommender-local",
                "mode": "public" if _state["public"] else "local",
                "credentials": bool(_state["credentials"]),
            })
            return
        if parsed.path == "/api/analyze":
            query = urllib.parse.parse_qs(parsed.query)
            term = (query.get("uid") or [""])[0].strip()
            refresh = (query.get("refresh") or [""])[0] in ("1", "true")
            client_ip = self.headers.get("X-Forwarded-For", "").split(",")[0].strip() or self.client_address[0]
            acquired = False
            try:
                # Rate limiting happens here, before either code path, so a
                # credential-less deployment (which proxies to the hosted
                # service) cannot be used to bypass the limit.
                acquired = enforce_rate_limit(client_ip)
                if not _state["credentials"]:
                    result = proxy_analyze(term, refresh=refresh)
                else:
                    result = analyze_user(term, refresh=refresh, client_ip=client_ip)
            except ApiError as exc:
                self._send_json(exc.status, {"ok": False, "error": exc.message})
                return
            except Exception as exc:  # noqa: BLE001
                self._send_json(500, {"ok": False, "error": f"分析失败: {type(exc).__name__}: {exc}"})
                return
            finally:
                if acquired:
                    _state["slots"].release()
            self._send_json(200, result)
            return
        self._serve_static(parsed.path, only_head=False)

    def do_HEAD(self):  # noqa: N802 (http.server API)
        parsed = urllib.parse.urlsplit(self.path)
        if parsed.path.startswith("/api/"):
            self._send_json(405, {"ok": False, "error": "Method not allowed"})
            return
        self._serve_static(parsed.path, only_head=True)

    def _send_dataset_headers(self, only_head=False):
        with open(dataset_path(), "rb") as fd:
            body = fd.read()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        if not only_head:
            self.wfile.write(body)


def main() -> int:
    parser = argparse.ArgumentParser(description="Serve taiko-recommender locally over HTTP.")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")), help="port to listen on (default: PORT env or 8000)")
    parser.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"), help="address to bind (default: 127.0.0.1)")
    parser.add_argument("--no-open", action="store_true", help="do not open the browser automatically")
    parser.add_argument(
        "--secret",
        help="path to a local JSON file with clientId/clientSecret for the personal analysis API",
    )
    parser.add_argument(
        "--landing",
        choices=["index", "personal"],
        default=os.environ.get("TAIKO_LANDING") or ("personal" if IS_FROZEN else "index"),
        help="which page to serve at / (portable exe defaults to personal)",
    )
    parser.add_argument(
        "--public",
        action="store_true",
        default=_state["public"],
        help="enable public-mode rate limiting (also TAIKO_PUBLIC=1)",
    )
    args = parser.parse_args()

    _state["landing"] = args.landing
    _state["public"] = bool(args.public)

    secret_file = args.secret or default_secret_file()
    try:
        credentials = load_credentials(secret_file)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"无法读取凭据文件 {secret_file}: {exc}", file=sys.stderr)
        return 1
    if credentials is None:
        if secret_file:
            print(f"凭据文件 {secret_file} 缺少 clientId/clientSecret 字段", file=sys.stderr)
            return 1
        up_base, _ = public_upstream()
        if up_base:
            print(f"个人分析 API: 本地未配凭据，将自动转发到在线分析服务（{up_base}），打开页面即可直接查询。", flush=True)
        else:
            print("个人分析 API: 未配置凭据且未配置在线服务。", flush=True)
    _state["credentials"] = credentials

    handler = functools.partial(Handler, directory=BUNDLE_DIR)
    httpd = None
    port = args.port
    for candidate in range(args.port, args.port + 20):
        try:
            httpd = LocalHTTPServer((args.host, candidate), handler)
            port = candidate
            break
        except OSError:
            continue
    if httpd is None:
        print(f"端口 {args.port}-{args.port + 19} 都被占用，换个 --port 再试。", file=sys.stderr)
        return 1

    url = f"http://{args.host}:{port}/"
    if port != args.port:
        print(f"端口 {args.port} 已被占用，改用 {port}。", flush=True)
    if credentials:
        source = f"--secret {secret_file}" if secret_file else "环境变量"
        print(f"个人分析 API: 已启用（凭据来源：{source}）", flush=True)
    print(f"打开首页: {url}（落地页：{args.landing}）", flush=True)
    print(f"个人分析（输入 ID 直接查）: {url}personal.html", flush=True)
    print(f"公开推荐池页面: {url}index.html", flush=True)
    if IS_FROZEN:
        print("便携模式：直接关闭本窗口即可停止服务。", flush=True)
    print("按 Ctrl+C 停止。", flush=True)

    if not args.no_open:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
