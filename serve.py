#!/usr/bin/env python3
"""Local preview server for taiko-recommender.

The site is fully static, but app.js loads data/recommend.json with fetch(),
so it has to be served over HTTP rather than opened via file://.

Usage:
    python serve.py              # http://127.0.0.1:8000, opens the browser
    python serve.py --port 9000  # custom port
    python serve.py --no-open    # do not open the browser
"""
import argparse
import functools
import http.server
import os
import sys
import threading
import webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))


class LocalHTTPServer(http.server.ThreadingHTTPServer):
    # On Windows SO_REUSEADDR lets a second socket bind a port that is already
    # in use, which would defeat the "port busy -> try next one" loop below.
    allow_reuse_address = os.name != "nt"


class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        # Local preview should always reflect the current data/recommend.json.
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main() -> int:
    parser = argparse.ArgumentParser(description="Serve taiko-recommender locally over HTTP.")
    parser.add_argument("--port", type=int, default=8000, help="port to listen on (default: 8000)")
    parser.add_argument("--host", default="127.0.0.1", help="address to bind (default: 127.0.0.1)")
    parser.add_argument("--no-open", action="store_true", help="do not open the browser automatically")
    args = parser.parse_args()

    handler = functools.partial(Handler, directory=ROOT)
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
    print(f"刷图推荐 · osu!taiko 本地预览: {url}", flush=True)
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
