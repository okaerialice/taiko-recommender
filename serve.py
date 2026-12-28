#!/usr/bin/env python3
"""Local preview server + personal analysis API for taiko-recommender.

The site is fully static, but app.js loads data/recommend.json with fetch(),
so it has to be served over HTTP rather than opened via file://.

On top of the static files this local server exposes two small endpoints for
the personal analysis page (personal.html):

    GET /api/health
        -> {"ok": true, "personal": true, "service": "taiko-recommender-local"}
    GET /api/analyze?uid=<username or id>
        Fetches the player's public taiko profile + top-100 scores through the
        osu! API v2 (client credentials) and returns personalized PP
        recommendations computed from data/recommend.json.

Credentials are read from the local environment (OSU_CLIENT_ID /
OSU_CLIENT_SECRET) or a --secret JSON file such as {"clientId": "...",
"clientSecret": "..."}; they are never written to disk or returned by the
server. The public GitHub Pages deployment stays purely static.

Usage:
    python serve.py                               # static (+ API if env vars set)
    python serve.py --secret D:/path/config.json  # read credentials from file
    python serve.py --port 9000                   # custom port
    python serve.py --no-open                     # do not open the browser
"""
import argparse
import functools
import http.server
import json
import os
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

_state = {
    "credentials": None,
    "token": None,
    "token_expires": 0.0,
    "dataset_mtime": None,
    "dataset": None,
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


def analyze_user(term):
    """Run the personal analysis for an osu! username or numeric id."""
    term = str(term).strip()
    if not term:
        raise ApiError(400, "缺少 uid 参数（osu! 用户名或 ID）")
    if not _state["credentials"]:
        raise ApiError(
            503,
            "未配置 osu! API 凭据：请用 --secret <config.json> 启动，"
            "或设置 OSU_CLIENT_ID / OSU_CLIENT_SECRET 环境变量后重启。",
        )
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
    return personal_analysis.analyze(user, scores, items, meta)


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
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802 (http.server API)
        parsed = urllib.parse.urlsplit(self.path)
        if parsed.path == "/api/health":
            self._send_json(200, {
                "ok": True,
                "personal": True,
                "service": "taiko-recommender-local",
                "credentials": bool(_state["credentials"]),
            })
            return
        if parsed.path == "/api/analyze":
            query = urllib.parse.parse_qs(parsed.query)
            term = (query.get("uid") or [""])[0].strip()
            try:
                result = analyze_user(term)
            except ApiError as exc:
                self._send_json(exc.status, {"ok": False, "error": exc.message})
                return
            except Exception as exc:  # noqa: BLE001
                self._send_json(500, {"ok": False, "error": f"分析失败: {type(exc).__name__}: {exc}"})
                return
            self._send_json(200, result)
            return
        if parsed.path == "/data/recommend.json":
            self._send_dataset_headers()
            return
        super().do_GET()

    def do_HEAD(self):  # noqa: N802 (http.server API)
        if urllib.parse.urlsplit(self.path).path == "/data/recommend.json":
            self._send_dataset_headers(only_head=True)
            return
        super().do_HEAD()

    def _send_dataset_headers(self, only_head=False):
        with open(dataset_path(), "rb") as fd:
            body = fd.read()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if not only_head:
            self.wfile.write(body)


def main() -> int:
    parser = argparse.ArgumentParser(description="Serve taiko-recommender locally over HTTP.")
    parser.add_argument("--port", type=int, default=8000, help="port to listen on (default: 8000)")
    parser.add_argument("--host", default="127.0.0.1", help="address to bind (default: 127.0.0.1)")
    parser.add_argument("--no-open", action="store_true", help="do not open the browser automatically")
    parser.add_argument(
        "--secret",
        help="path to a local JSON file with clientId/clientSecret for the personal analysis API",
    )
    args = parser.parse_args()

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
        print(
            "个人分析 API: 未配置凭据（把 config.json 放在程序同目录、设置 "
            "OSU_CLIENT_ID/OSU_CLIENT_SECRET 环境变量或使用 --secret <config.json> 均可启用）",
            flush=True,
        )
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
    print(f"刷图推荐 · osu!taiko 本地预览: {url}", flush=True)
    print(f"个人分析页面: {url}personal.html", flush=True)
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
