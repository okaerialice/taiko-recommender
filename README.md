# Beatmap Picks · osu!taiko

[中文](README.zh.md) | **English**

## Limitations (read first)

- **Built for higher-skill players.** Personal analysis targets players pushing high PP and breaking into their Top 100. Any public account can be queried, but when the fitted comfort star is below `5.0★` the picks are stretch targets and the page shows an extra warning.
- **Small, sampled candidate pool.** 320 ranked osu!taiko beatmaps × 8 mod combinations = 2,560 entries (200 most-played maps + 120 high-star maps stratified from the 7.2–8.2★ crossover band and the >8.2★ band), rebuilt monthly — not the full ranked catalogue, so recent or low-play maps may be missing.
- **PP and pass rate are public-API estimates.** Predicted PP uses osu!lazer's TaikoPerformanceCalculator formula at full combo and 97% reference accuracy; the public attributes endpoint does not expose `rhythm_difficulty` / `consistency_factor`, so no rhythm or consistency penalty is applied (factor 1.0). `passRate` is an all-mod community pass rate with small-sample smoothing. Neither equals your actual score.
- **Personal predictions are heuristics, not a trained model.** The public site fits comfort points from your public Top100 (separate curves for non-rate and DT/NC/HT plays, with no extra DT penalty when the rate curve applies; with fewer than five non-rate plays it falls back to the overall Top100 median accuracy and 75th-percentile star), then applies per-star/per-mod deductions and a normal approximation for break probability (σ = 15% of predicted PP). The high-rank ML experiment is not enabled publicly; nothing is a guarantee, and maps you have not played show `—`.
- **Top-rank net gain is near zero by design.** Under osu!'s 0.95-weighted Top100, a world-top player's scores are dense and high, so a new play must beat the 100th score (often >1,100 PP) to move the total and the weighted marginal gain stays tiny. The high-star pool and a relaxed pass-rate floor (25% → 5% for high-skill profiles) make those push targets visible; when every reachable candidate has less than 1 PP expected gain, the page defaults to sorting by predicted PP and explains the zero-gain rows instead of pretending they are improvements.
- **Only eight mod combinations.** NM, HD, HR, DT, HD+HR, HD+DT, HR+DT and HD+HR+DT. No other mods, custom rates, multiplayer or replay analysis, and no automatic beatmap download.
- **Public account required.** No login and no personal OAuth; private or nonexistent scores simply cannot be looked up.
- **Shared quota and caching.** The hosted zero-setup lookup uses one shared osu! OAuth client with per-IP rate limiting (30 requests/min), a concurrency cap (4) and a 10-minute cache. Results can be up to 10 minutes stale, and requests may be throttled at peak. Self-hosting or the portable exe can use your own OAuth client.
- **Hosting and platform limits.** GitHub Pages serves only static files; live lookup depends on the hosted analysis service (currently on an agent-harness hosting environment — migration steps in [DEPLOY.md](DEPLOY.md)). The portable exe is Windows x64 only; self-hosting needs a free osu! OAuth app and a long-running process.
- **Translations may lag.** Chinese is the primary authoring language; English pages and docs may trail the latest data or feature changes.

## What it is

A **public static recommendation site** for osu!taiko. The interaction model is inspired by AlphaOSU, but the frontend and data layer were written completely from scratch — no code reuse from AlphaOSU and no dependency on its closed-source API, so there is no licensing risk.

- Both the public pool and the personal page are **bilingual (Chinese / English)**: switch instantly with the `中文 / EN` toggle in the header / next to the nav (choice saved in `localStorage`; `?lang=en` shares an English link directly).
- The public beatmap pool is pure static HTML / CSS / JS reading `data/recommend.json`, hosted on GitHub Pages and deployed automatically on every push to `main` (`.github/workflows/pages.yml`).
- **Personal analysis (instant lookup by ID)**: `personal.html` lets you type an osu! username / user ID and get results immediately — visitors **do not need to log in, register an OAuth app, or fill in a Client Secret**.
- `serve.py` provides a same-origin `/api/analyze`: with local credentials it computes locally; without them it proxies to the hosted analysis service configured in `api-config.js`. On purely static hosts such as GitHub Pages, the frontend calls the hosted service directly (cross-origin with `sharecode`).

## Quick start (zero setup)

- **Online personal lookup (homepage opens straight to the ID input)**: <https://taiko-personal.app.workbuddy.host/?sharecode=QOVHRNWYLQ>
  - When sharing, copy the **full URL** including `?sharecode=...`; on first visit the browser sets a cookie so in-site navigation no longer needs the parameter.
- **GitHub Pages personal lookup (Chinese default)**: <https://okaerialice.github.io/taiko-recommender/personal.html> (connects to the hosted analysis API automatically)
- **English version**:
  - <https://okaerialice.github.io/taiko-recommender/personal-en.html> (redirects to the English UI)
  - Or click **`中文` / `EN`** next to the top navigation on any personal page to switch instantly; you can also append `?lang=en` / `&lang=en` to any link (your choice is remembered).
  - Example share link with an ID: <https://okaerialice.github.io/taiko-recommender/personal.html?lang=en&uid=villkiss520>

## Screenshots

Personal analysis (English UI; switch to Chinese via the navbar toggle):

![Player profile and filter panel](assets/screenshot-profile-en.png)

![Personalized picks table: predicted PP, break chance and Top100 gain](assets/screenshot-table-en.png)

Public beatmap pool:

![Public pool homepage](assets/screenshot-pool.png)

Brand icon: `assets/icon-512.png` / `assets/icon-256.png` (also published on Pages at `https://okaerialice.github.io/taiko-recommender/assets/...`).

## Local preview

Because `app.js` calls `fetch('data/recommend.json')`, open the site over HTTP (double-clicking `index.html` will not work):

```bash
python serve.py                     # http://127.0.0.1:8000 (landing: public pool)
python serve.py --landing personal  # use personal analysis as the / landing page
python serve.py --port 9000         # custom port; auto-increments if busy (also reads PORT env)
python serve.py --no-open           # start the server without opening a browser
```

`serve.py` uses only the Python standard library, sends `Cache-Control: no-store`, and enforces a **static file allowlist**: only the pages, JS/CSS and `data/recommend.json` are reachable over HTTP; `config.json`, `.py` source files, `.git` and dotfiles always return 404.

## Windows portable build (no-install exe)

Windows users who do not want to install Python can download the portable zip from [GitHub Releases](https://github.com/okaerialice/taiko-recommender/releases):

- Extract and double-click `taiko-personal.exe` (personal lookup build): starts a local server and **opens the personal analysis page directly**.
- **Zero-config lookup**: by default it reads public osu! data through the hosted analysis service (no `config.json` needed) and can look up any player's ID.
- **Optional fully local mode**: advanced users who want to bypass the hosted service can copy `config.example.json` to `config.json` next to the exe and fill in their own `clientId` / `clientSecret`; the distribution never bundles real secrets.
- Running from source also picks up a `config.json` next to `serve.py` (priority: `--secret` > environment variables > same-directory `config.json`).
- **Automatic dataset sync**: on startup (and every 6 hours while running) it fetches the latest `data/recommend.json` from GitHub Pages / raw GitHub into a per-user cache (`%LOCALAPPDATA%\taiko-personal\` on Windows) and picks the newest snapshot by `generatedAt` among the external file, the synced cache and the bundled copy; downloads are validated with the same validator CI uses, and any failure/offline state falls back silently (`TAIKO_DATA_SYNC=0` disables it).

### Building the portable exe yourself

The build is defined by `taiko-personal.spec` (PyInstaller), with `build_portable.py` as a convenience wrapper:

```bash
python -m pip install pyinstaller
python build_portable.py                       # produces dist/taiko-personal.exe
python build_portable.py --zip --tag v0.4.0    # also packages an uploadable zip
```

- The spec bundles the static pages and `data/recommend.json` into a single-file exe; `config.json` and an external `data/recommend.json` are read from next to the exe at runtime, so **real credentials are never packaged into the artifact**.
- Verify locally after building: `dist/taiko-personal.exe --no-open --port 8000`
- `build_portable.py --zip` includes `config.example.json` and the READMEs in the zip for reference.

## Personal analysis (online + local)

`personal.html` follows AlphaOSU's pp-recommend interaction: enter an osu! username or numeric ID → see a player profile and a personalized recommendation table.

Endpoint selection (automatic, no user intervention):

1. Same-origin `/api/health` reports credentials configured → compute with the local API.
2. Same-origin `/api/health` has no credentials but `TAIKO_PUBLIC_API` is set → same-origin proxy to the hosted service (falling back to direct cross-origin calls on failure).
3. Purely static page (e.g. GitHub Pages) → call the hosted service directly using `TAIKO_PUBLIC_API` + `TAIKO_PUBLIC_SHARECODE` from `api-config.js`.

Self-hosting a full local API (optional):

```bash
python serve.py --secret D:/path/to/config.json     # config.json: {"clientId": "...", "clientSecret": "..."}
# or: export OSU_CLIENT_ID=... OSU_CLIENT_SECRET=... && python serve.py
# open http://127.0.0.1:8000/personal.html
```

Server-side protection: public mode (`--public` or `TAIKO_PUBLIC=1`) enables per-IP rate limiting (30 requests/60s by default) and a concurrency cap (4 by default); results are cached in memory for 10 minutes (`TAIKO_CACHE_TTL` tunable), and the "Sync osu! data now" button passes `refresh=1` to bypass the cache and refetch fresh scores.

- Accepts either an osu! username or numeric ID; reads public osu! profile + Taiko Top100 via client credentials and computes in memory without persisting personal scores.
- **Profile fit**: median accuracy / star rating of the non-rate (non-DT/NC/HT) Top100 defines the "comfort point"; expected accuracy drops 2.2% per additional star, with additive Mod penalties (DT −1.2%, HD −0.8%, HR −1.5%) and an 80% floor.
- **Predicted PP**: recalculated with `taiko_pp` (full-combo assumption) at the predicted accuracy, using `od / totalHits / monoStamina` from `data/recommend.json`.
- **Net gain `gain`**: difference in the `0.95ⁿ`-weighted Top100 total before vs. after inserting the predicted PP; PP/h = predicted PP ÷ estimated duration (shortened 1.5× for DT).
- **Gate**: Modded★ ≤ comfort + 1.15★ and community pass rate ≥ 25%; "Reachable only" is on by default and can be turned off to see all candidates.
- **Efficiency sort & display**: the personal picks table adds a `PP / hour` column (predicted PP ÷ estimated duration, DT shortens 1.5×), and the sort dropdown supports `PP per hour`.
- Recent player names are stored only in browser `localStorage`; credentials come from `--secret` or environment variables, are never saved or returned by `serve.py`, and `config.json` is in `.gitignore`.
- **"Filter maps" panel** (features modelled on AlphaOSU's filter panel, styled with this site's dark theme):
  - Search maps by title / id / version
  - Dual-range Top100 chance slider (0–100%, using community pass rate `passRate` as proxy)
  - Dual-range star rating slider (bounds derived dynamically from the dataset)
  - Hide played maps (detected from public Top100; older scores outside Top100 cannot be identified)
  - Reachable-only toggle (default on; Modded★ ≤ comfort + 1.15★ and pass rate ≥ 25%, can be disabled)
  - Mod combination checkboxes (NM / HD / HR / DT / HD+HR / HD+DT / HR+DT / HD+HR+DT — 8 combos, exact union of selected tags) and sort key (Potential PP gain / PP gain if beaten / Predicted PP / Break chance / Top100 chance / Star rating)
  - "Sync osu! data now" button: sends `refresh=1` to bypass the server cache and recompute from the player's latest public profile and Top100
- Limitations: full-combo assumption is optimistic and ignores misses and form fluctuations; accuracy is extrapolated from Top100 — use for map-picking guidance only, not as a guaranteed score prediction.

## Interface

Dark editorial canvas + oversized headline + Bento overview, using system fonts only, with no external dependencies and no `backdrop-filter` / `blur()`:

- Brand header, section anchors, **`中文 / EN` language toggle**, **Performance mode** toggle (persisted in `localStorage`; auto-enabled on low FPS or reduced-motion/data-saver, disabling noise, glow, marquee and animations); all static copy, dynamic table and chart texts refresh instantly on switch
- Hero overview + rotating keyword marquee
- `01 Pool overview`: Bento stat cards (candidate count, top PP/h, average survival rate, item count, baseline accuracy)
- `02 Filter & sort`: mode segments, Mod-combo multi-select tags (8 combos; exact union of selected tags, so HD does not include HD+HR), dual-range star slider (dynamic bounds), minimum survival rate, sort key, one-click reset
- `03 Gain × difficulty`: hand-written SVG scatter plot (X = star rating, Y = PP/h, colored by Mod, hover for details)
- `04 Recommended maps`: table view (survival bar, estimated PP, PP/h, length); click a title to open the osu! beatmap page
- `05 How these numbers are made?`: expandable methodology and privacy notes

## Deployment configuration (read before self-hosting publicly)

> To move the hosted personal-analysis service to another platform (or off the current agent-harness hosting), see [DEPLOY.md](DEPLOY.md) (English; Chinese: [DEPLOY.zh.md](DEPLOY.zh.md)): requirements, Docker / VPS examples, switching `api-config.js`, and post-migration checks.

`serve.py` doubles as a production server. **Read this whole section before exposing it publicly** — missing a few switches silently disables protections.

### Environment variables

| Variable | Default | Purpose | Consequence if missing |
| --- | --- | --- | --- |
| `TAIKO_PUBLIC` | unset (non-public mode) | Enable public mode: **per-IP rate limiting and global concurrency cap** | **Most severe**: without it rate limiting is completely off and the shared osu! OAuth client can be abused |
| `TAIKO_RATE_LIMIT` | `30` | Max queries per IP per 60s window | Default is sufficient; usually no need to change |
| `TAIKO_MAX_CONCURRENCY` | `4` | Max concurrent osu! API queries | Too high may trigger osu! API rate limits |
| `TAIKO_CACHE_TTL` | `600` | In-memory result cache TTL (seconds) | Cache hits **do not consume rate-limit quota** (nor hit osu! API); lowering it increases upstream load |
| `TAIKO_LANDING` | `index` | Landing page (`index` public pool / `personal` personal analysis) | Portable exe defaults to `personal` |
| `TAIKO_DATA_SYNC` | `1` | Fetch the latest dataset snapshot on startup / periodically (`0` disables) | Off: only manual/bundled data is used |
| `TAIKO_DATA_SYNC_URLS` | Pages + raw GitHub URLs | Comma-separated sync sources tried in order | Custom mirrors / testing |
| `TAIKO_DATA_SYNC_TIMEOUT` / `TAIKO_DATA_SYNC_INTERVAL` | `4` s / `21600` s | Total sync timeout / background refresh interval (0 = no periodic refresh) | Portable startup waits at most ~4 s |
| `TAIKO_DATA_CACHE_DIR` | `%LOCALAPPDATA%\taiko-personal` (`~/.cache/taiko-personal` on Linux) | Cache directory for the synced dataset | Falls back to the system temp directory if unwritable |
| `OSU_CLIENT_ID` / `OSU_CLIENT_SECRET` | none | osu! OAuth client credentials | When unset, requests are forwarded to the hosted service in `api-config.js` |
| `TAIKO_PUBLIC_API` / `TAIKO_PUBLIC_SHARECODE` | read from `api-config.js` | Hosted analysis service URL and sharecode | Without them, local pages cannot query with zero setup |

Equivalent CLI flags: `--public` (same as `TAIKO_PUBLIC=1`), `--secret <config.json>`, `--landing`, `--port`, `--host`, `--no-open`.

### Must run behind a trusted reverse proxy

Rate limiting buckets by **client IP**, taken from:

```python
client_ip = self.headers.get("X-Forwarded-For", "").split(",")[0].strip() or self.client_address[0]
```

- ✅ Trusted reverse proxy (Nginx / Caddy / Cloudflare / gateway) **with `X-Forwarded-For` correctly set** → each visitor gets their own bucket, as intended.
- ❌ Exposed directly without a trusted proxy → everyone shares one bucket; 30/min becomes a **global** limit where one user blocks everyone.
- ❌ Proxy present but **does not forward `X-Forwarded-For`** → same as above, degrades to a global bucket.
- ⚠️ If the proxy allows clients to spoof that header, overwrite it at the proxy layer instead of passing the client-supplied value through.

### The sharecode is intentionally public

`TAIKO_PUBLIC_SHARECODE` in `api-config.js` is an **intentionally public** access token — the goal is "anyone can look up any osu! ID without registering an OAuth app". It is not a secret, therefore:

- Keeping it in plaintext in the repository is by design; no need to hide it.
- What `serve.py` itself enforces is the **per-IP rate limit + concurrency cap under `TAIKO_PUBLIC=1`**. It does **not** validate the sharecode, and it answers with `Access-Control-Allow-Origin: *`.
- The `?sharecode=...` gate on the current example URL is provided by the outer gateway (the agent-harness hosting environment). If you need the same gate when self-hosting, add it at the reverse proxy (Nginx / Caddy / Cloudflare Access, etc.); otherwise anyone who knows the URL can call `/api/analyze` (still rate-limited).
- CLI tools such as `curl` are not subject to CORS, which is expected behavior for a public service.
- To switch to a private deployment, replace the URL and sharecode in `api-config.js` and configure your own `--secret` for `serve.py`; step-by-step instructions are in [DEPLOY.md](DEPLOY.md).

### Pre-launch checklist

```bash
# 1) Public mode must be active (mode=public)
curl -s http://127.0.0.1:8000/api/health
#   Expected: {"ok":true,...,"mode":"public","credentials":true}

# 2) Rate limiting must work: 31 requests, the 31st should return 429
for i in $(seq 1 31); do
  curl -s -o /dev/null -w "%{http_code}\n" "http://127.0.0.1:8000/api/analyze?uid=$$RANDOM"
done | sort | uniq -c
#   Expected: a 429 appears

# 3) Static allowlist must block sensitive files (all should be 404)
for f in config.json scripts/build_dataset.py tests/test_serve.py .gitignore; do
  echo -n "$f -> "; curl -s -o /dev/null -w "%{http_code}\n" "http://127.0.0.1:8000/$f"
done
```

> **Two pitfalls in check #2**:
> - Use **distinct `uid` values** (`$$RANDOM`). Cache hits return before the rate-limit check, so repeating the same uid will not trigger 429.
> - Rate limiting **also applies to the proxy path** — even when no local credentials are configured and `/api/analyze` forwards to the hosted service, the limit still fires. So this check works without real credentials.

### Fixed rate-limit bypass (historical behavior)

Early versions applied rate limiting inside `analyze_user()`, while deployments without local credentials took the `proxy_analyze()` forwarding branch — bypassing the limiter and allowing unlimited forwarding to the hosted service. Rate limiting has been moved up to the request handler so both paths are protected, and this is locked in by `test_rate_limit_applies_to_proxy_path` in `tests/test_serve.py`.

### GitHub Pages (purely static)

`pages.yml` publishes only the static assets themselves (7 root static files + `data/recommend.json` + `assets/*.png` images; excluding `tests/`, `scripts/`, `serve.py` and the READMEs). With no backend, personal analysis calls the hosted service configured in `api-config.js` (cross-origin + sharecode).

## Dataset generation

`scripts/build_dataset.py` uses only osu! API v2 **client credentials (public endpoints)** and the Python standard library; it never touches personal OAuth credentials or score databases:

```bash
export OSU_CLIENT_ID=...
export OSU_CLIENT_SECRET=...
python scripts/build_dataset.py --limit 200 --hard-limit 120   # ~45 min full build; current data/recommend.json is 320 maps × 8 combos = 2,560 items
```

- `--limit` is the most-played pool size (each beatmap produces 8 Mod combinations: NM/HD/HR/DT/HD+HR/HD+DT/HR+DT/HD+HR+DT); `--limit 50` takes ~7 min, `--limit 500` ~80 min.
- `--hard-limit` (default `120`, `0` disables) adds the high-star stratified supplement: 60% picked by play count from the base-star 7.2–8.2★ band (whose modded combos cover 9.5–11.5★) and the rest from the >8.2★ band, scanned deterministically from `sort=difficulty_desc` and requiring `--min-plays`.
- `--reuse-existing` keeps already-generated beatmap × mod entries from `--output` and only fetches attributes for new maps (a crash-safe `.partial` checkpoint is written every 10 maps); useful for local incremental rebuilds.
- Credentials can also be passed via `--client-id` / `--client-secret`; `config.example.json` in the repo root is only a field template and is never read automatically.
- Current `data/recommend.json` (generated 2026-12-30): 320 ranked taiko beatmaps × 8 Mod combos = 2,560 items (200 most-played + 120 high-star), overall community pass rate 22.2%.

### Automated dataset rebuild (GitHub Actions)

`.github/workflows/rebuild-dataset.yml` keeps the pool fresh:

- **Triggers**: monthly on the 1st at 03:00 UTC, or manual `Run workflow` (optional `limit` default `200`, `hard_limit` default `120`; a full 320-map build takes ~45–50 minutes at the 1.05 s request pace).
- **Flow**: `scripts/build_dataset.py --limit 200 --hard-limit 120` → `scripts/validate_dataset.py` → `python -m unittest discover -s tests` → if `data/recommend.json` changed, `github-actions[bot]` commits and pushes, then explicitly dispatches Pages via `gh workflow run pages.yml` (pushes made with `GITHUB_TOKEN` do not trigger `on: push` workflows); unchanged runs commit nothing.
- **Required secrets**: add `OSU_CLIENT_ID` and `OSU_CLIENT_SECRET` in **Settings → Secrets and variables → Actions** (used only for public client-credentials endpoints; no user scores or personal OAuth). The workflow fails with a clear message when they are missing.
- Local rebuilds still work with the command above; commit the validated `data/recommend.json`.
- **Client sync**: `serve.py` fetches the latest snapshot on startup and periodically, so after Pages updates, v0.4.0+ portable builds and a redeployed hosted service pick up new data without manual copying; shipping new `serve.py` code itself still requires a new portable release / hosted redeploy.

### Public methodology

- **Beatmap pool**: ranked osu!taiko beatmaps from `/beatmapsets/search`: the `--limit` most-played maps (`sort=plays_desc`, to ensure community sample size) plus the `--hard-limit` high-star stratified supplement scanned from `sort=difficulty_desc` (60% in the 7.2–8.2★ base-star band and the rest >8.2★, highest play count first, at least `--min-plays`).
- **Modded star rating**: for each beatmap's 8 Mod combinations (NM, HD, HR, DT, HD+HR, HD+DT, HR+DT, HD+HR+DT; API `mods` takes an acronym array such as `["HD","HR"]`), call `POST /beatmaps/{id}/attributes` and use the real `star_rating`, `max_combo` and `mono_stamina_factor`.
- **Survival rate `passRate`**: community aggregate pass rate `passcount / playcount` from public beatmap stats, smoothed toward the pool-wide pass rate for small samples (`--prior-plays` defaults to 50). The public API does not expose per-Mod pass counts, so this is an all-Mod aggregate; beatmaps below `--min-plays` (default 50) are excluded.
- **Estimated PP `netPP`**: ports the open-source osu!lazer `TaikoPerformanceCalculator` (difficulty version 20260706), estimating a single play under "full combo + reference accuracy (`--reference-accuracy`, default 0.97)" with real public Modded attributes. The public attributes endpoint returns `mono_stamina_factor` (used), but not `rhythm_difficulty` / `consistency_factor`, so no rhythm penalty is applied and `consistency_factor` is set to 1.0 — an explainable public-data estimate, not any player's actual score.
- **PP/h `ppPerHour`**: `netPP ÷ estimated duration (hours)`, with DT shortening duration by 1.5×.
- API rate limit is ~60 requests/min; the script spaces requests by 1.05s by default (`--pace` tunable); `--limit 200` takes ~30 min and the full 320-map build ~45–50 min (8 attribute requests per beatmap).

Output fields: `generatedAt`, `notice`, `items[]` (`id/title/star/mods/lengthSec/gameMode/passRate/netPP/ppPerHour/note/url/od/totalHits/monoStamina`), where `netPP` means "estimated single-play PP" (field name kept for frontend compatibility); `od / totalHits / monoStamina` are inputs to `taiko_pp`, retained so local personal analysis can recompute PP at the player's accuracy. **No personal OAuth credentials or score databases may ever enter this public repository.**

## Tests & validation

```bash
python -m unittest discover -s tests -v   # 80 standard-library unit tests
python scripts/validate_dataset.py         # standalone validation of data/recommend.json
```

- `tests/test_build_dataset.py` (20 tests), no third-party dependencies: `taiko_pp` (monotonicity, HD bonus, invalid input), `smoothed_pass_rate` (smoothing & bounds), `beatmap_title`, `estimate` fields and `ppPerHour` derivation, `search_ranked_taiko` / `search_hard_taiko` / `fetch_beatmaps` / `fetch_attributes` (mocked HTTP pagination and params), incremental `--reuse-existing` build, dataset validator bad-data detection, local-only asset references in pages, and public-pool bilingual hooks.
- `tests/test_personal_analysis.py` (31 tests): accuracy fit / gate / rate curve & top-100 fallback, dynamic pass-rate floor, suggested sort, `gain_for_break` / `break_probability` formulas, `currentPP` and unplayed-map rules, refusing to compute when `od/totalHits` are missing, localStorage credential helper, PP/hour sort & column, and the high-skill scope notice.
- `tests/test_serve.py` (18 tests): static allowlist blocking `config.json` / source / dotfiles / path traversal (`%2e%2e`), `/api/health` and `/api/analyze` routes, public-mode rate limiting and concurrency cap, plus dataset auto-sync (cache writes, identical-snapshot skip, invalid/stale snapshot rejection, multi-source fallback, timeout budget, offline fallback, corrupt cache handling).
- `tests/test_packaging.py` (11 tests): spec must include all static files without credentials, Pages publishes only `_site`, `serve.py` / `tests/` / `scripts/` stay private, `assets/` allows PNG images only, all local assets referenced by pages are staged, and the dataset-rebuild workflow only uses Secrets without hardcoded credentials.
- `scripts/validate_dataset.py` validates `data/recommend.json`: required fields, value ranges, `ppPerHour` consistency with `netPP`/length, URL format, duplicate `(id, mods)`; usable locally or in CI.
- `.github/workflows/pages.yml` runs these tests and validation before deploying, so bad data never goes live.

## Privacy & license

- This site collects no visitor data and requests no osu! user authorization.
- Code is licensed under MIT; there is no code reuse from the upstream AlphaOSU repository.
