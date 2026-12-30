# Deployment & migration (moving off the current hosted environment)

中文版：[DEPLOY.zh.md](DEPLOY.zh.md)

The project has three parts, with clear dependencies:

| Part | Runs on | Depends on the current agent-harness hosting? |
| --- | --- | --- |
| Public pool + static personal page | GitHub Pages (`pages.yml`) | No (but personal lookup defaults to the hosted analysis service in `api-config.js`) |
| Hosted personal analysis service (`serve.py`) | Currently an agent-harness hosting environment, example URL `https://taiko-personal.app.workbuddy.host` | **Yes** |
| Portable exe / local `python serve.py` | The user's machine | No (the exe bundles its own backend; without local credentials it proxies to the hosted service above) |
| Monthly dataset rebuild (`rebuild-dataset.yml`) | GitHub Actions + repository secrets | No |

So if you stop using the current harness, **only the hosted personal analysis service needs to move**. The GitHub repository, Pages, Actions, Releases, osu! OAuth app and secrets all stay under your own account.

## Pick a route

1. **Zero ops (recommended for personal use)**: don't move anything — just use the portable exe from Releases. It bundles the full backend and dataset sync and depends on no online service.
2. **Keep web lookup**: deploy `serve.py` anywhere that can run a long-lived process (VPS, NAS, Render / Railway / Fly.io / Koyeb, …), then point `api-config.js` at the new address (see below).
3. **Keep the static pool only**: do nothing; only the online lookup on `personal.html` stops working (the page itself still opens).

## Deploying `serve.py` (minimum requirements)

`serve.py` uses only the Python standard library — no `pip` dependencies — but it needs the static files, `data/recommend.json`, and `scripts/personal_analysis.py` + `scripts/validate_dataset.py` (both are imported by `serve.py`).

**Required environment variables**

| Variable | Value | Notes |
| --- | --- | --- |
| `TAIKO_PUBLIC` | `1` | Enables per-IP rate limiting and the global concurrency cap; mandatory for public deployments |
| `OSU_CLIENT_ID` / `OSU_CLIENT_SECRET` | Your osu! OAuth app credentials | **Always set these.** Without them, `serve.py` proxies to the hosted service in `api-config.js` — which is still the harness-hosted instance |
| `TAIKO_LANDING` | `personal` | Makes `/` open the personal lookup directly |
| `PORT` | Injected by the platform (default `8000`) | `serve.py` reads this variable by default |
| `TAIKO_DATA_CACHE_DIR` | A writable directory (use a persistent volume) | Defaults to the user cache/temp dir; container rebuilds lose the cache but this is harmless (it re-syncs on startup) |

Optional: `TAIKO_RATE_LIMIT` (default 30 requests / 60 s / IP), `TAIKO_MAX_CONCURRENCY` (4), `TAIKO_CACHE_TTL` (600), `TAIKO_DATA_SYNC` / `TAIKO_DATA_SYNC_URLS` / `TAIKO_DATA_SYNC_INTERVAL`, `TAIKO_PUBLIC_API` / `TAIKO_PUBLIC_SHARECODE`.

**Start command**

```bash
python3 serve.py --host 0.0.0.0 --landing personal --public --no-open
```

- `--host 0.0.0.0` is required (the default binds only `127.0.0.1`); `--no-open` is required, otherwise it tries to launch a browser
- Credentials can alternatively be passed via `--secret /path/to/config.json`
- The platform must support a **long-running HTTP process**. A single `/api/analyze` call can take several seconds to low tens of seconds while calling the osu! API; raise reverse-proxy/platform read timeouts to ≥ 60 s (short-timeout serverless functions are not suitable)
- Health check: `GET /api/health`; expect `"mode":"public"` and `"credentials":true`; dataset sync status is under `dataSync`
- Only port 443 needs to be open (TLS terminated by the reverse proxy); never expose port 8000 directly

**Layout**

```
/opt/taiko-personal/
├── serve.py
├── index.html  personal.html  personal-en.html
├── styles.css  app.js  personal.js  api-config.js
├── data/recommend.json
└── scripts/personal_analysis.py  scripts/validate_dataset.py
```

## Access control: what `serve.py` actually does

- `serve.py` **does not validate the `sharecode`**, and its responses carry `Access-Control-Allow-Origin: *`. The current `?sharecode=...` gate is provided by the harness hosting gateway, not by `serve.py`
- The protections built into `serve.py` are: the static file whitelist, and per-IP rate limiting + the concurrency cap under `TAIKO_PUBLIC=1`
- In other words, after moving, **anyone who knows the address can call `/api/analyze`** (within the rate limit, consuming your osu! OAuth client quota)
- To keep a "only people with the link can use it" gate, add one yourself at the reverse proxy/gateway: e.g. Cloudflare Zero Trust, Caddy `basic_auth`, Nginx checking `?sharecode=` and then setting a cookie, or routing only the Pages `/api/` calls through a validating proxy
- `X-Forwarded-For` must be set by a trusted reverse proxy that **overwrites** any client-supplied value; otherwise every client shares one rate-limit bucket (30 requests/minute becomes a global bottleneck)

## Example A: Docker + PaaS (Render / Railway / Fly.io / Koyeb, …)

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY serve.py index.html personal.html personal-en.html styles.css app.js personal.js api-config.js ./
COPY scripts/personal_analysis.py scripts/validate_dataset.py ./scripts/
COPY data/recommend.json ./data/
ENV TAIKO_PUBLIC=1 TAIKO_LANDING=personal PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["python3", "serve.py", "--host", "0.0.0.0", "--public", "--no-open"]
```

- Platform settings: environment variables `OSU_CLIENT_ID` and `OSU_CLIENT_SECRET` (`PORT` is injected by the platform and read by `serve.py` automatically); health check path `/api/health`; if the platform requires a fixed listen port, make sure no stale process holds it
- Free tiers may sleep or cold-start; container restarts reset the cache directory, and dataset sync re-runs on startup (falling back to the bundled snapshot if it fails)

## Example B: your own VPS (systemd + Caddy)

`/etc/systemd/system/taiko-personal.service`:

```ini
[Unit]
Description=taiko-personal
After=network.target

[Service]
WorkingDirectory=/opt/taiko-personal
EnvironmentFile=/etc/taiko-personal.env
ExecStart=/usr/bin/python3 /opt/taiko-personal/serve.py --host 127.0.0.1 --landing personal --public --no-open
Restart=always
RestartSec=3
DynamicUser=yes
StateDirectory=taiko-personal

[Install]
WantedBy=multi-user.target
```

`/etc/taiko-personal.env` (`chmod 600`):

```ini
TAIKO_PUBLIC=1
TAIKO_LANDING=personal
OSU_CLIENT_ID=...
OSU_CLIENT_SECRET=...
TAIKO_DATA_CACHE_DIR=/var/lib/taiko-personal
```

Caddy (automatic HTTPS and `X-Forwarded-For` handling):

```caddyfile
taiko.example.com {
    reverse_proxy 127.0.0.1:8000
}
```

## Switching to the new service

1. Verify the new deployment first: `/api/health` shows `mode=public` and `credentials=true`; `/api/analyze?uid=villkiss520` returns `"ok": true`
2. Edit `api-config.js`:
   ```js
   window.TAIKO_PUBLIC_API = "https://your-new-domain";
   window.TAIKO_PUBLIC_SHARECODE = "";   // leave empty if the new gateway does not check a sharecode
   ```
3. Push to `main` and `pages.yml` redeploys Pages automatically; bump the `api-config.js?v=...` version parameter in `personal.html` to avoid Pages' 10-minute cache serving the old config
4. Update the online entry links at the top of `README.md` / `README.zh.md`; replace any other references to the old address (promotion posts, bookmarks)
5. The portable exe embeds the old `api-config.js` and must be rebuilt with `build_portable.py` and republished (older exes bundle their own backend and are unaffected)
6. Rollback: change `api-config.js` back; the new backend runs independently and does not affect the GitHub Pages static pool

## Dataset sync

- On startup and periodically (every 6 hours by default), `serve.py` fetches the latest `recommend.json` from `TAIKO_DATA_SYNC_URLS` and picks the newest by `generatedAt` (external `data/recommend.json` > cache > bundled snapshot), falling back automatically on failure
- The default sync sources are this repository's Pages and raw GitHub URLs; if you fork the repo and keep the monthly rebuild, point `TAIKO_DATA_SYNC_URLS` at your own two URLs (comma-separated)
- For a fully offline deployment, set `TAIKO_DATA_SYNC=0` and use the `data/recommend.json` you have
- `dataSync.lastResult` / `lastSuccess` / `lastError` in `/api/health` are handy for troubleshooting

## Post-migration checks

```bash
# Public mode + credentials + dataset version
curl -s https://your-new-domain/api/health

# Normal lookup (a real player)
curl -s "https://your-new-domain/api/analyze?uid=villkiss520" | head -c 200

# Sensitive files must return 404
for f in config.json scripts/build_dataset.py tests/test_serve.py .gitignore; do
  echo -n "$f -> "; curl -s -o /dev/null -w "%{http_code}\n" "https://your-new-domain/$f"
done
```

For rate-limit verification (use random uids to avoid cache hits) see the pre-launch checklist in `README.md`.
