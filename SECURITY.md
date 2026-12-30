# Security Policy

[中文](SECURITY.zh.md)

## Supported versions

| Version | Security fixes |
| --- | --- |
| `main` branch | ✅ |
| Latest release (currently `v0.4.x`) | ✅ |
| Older releases | ❌ please upgrade first |

## Reporting a vulnerability

Please **do not** disclose an unfixed security issue in a public issue, PR or discussion. Use GitHub's private vulnerability reporting:

<https://github.com/okaerialice/taiko-recommender/security/advisories/new>

Include as much as you can: affected version or commit, reproduction steps, impact (can credentials be read / rate limits bypassed / files that should stay private be exposed on Pages or in the portable build?), and any suggested fix.

This is a personally maintained project, so responses are best-effort. Once a fix ships, credit will be given in the release notes if you wish.

## Scope and notes

- **Credentials**: the project reads osu! OAuth credentials only from environment variables or a local `--secret config.json`; no page, JS, static asset or Pages artifact should ever contain them. If credentials leak into the repository or a published artifact, report it privately as above.
- **The `sharecode` is not a secret**: `TAIKO_PUBLIC_SHARECODE` in `api-config.js` is an intentionally public access token so anyone can look up a player without registering an app. Finding it is not a vulnerability.
- **Static file whitelist**: `serve.py` only serves the 8 files in `ALLOWED_STATIC`; everything else (`config.json`, source code, `.git`, logs, …) must return 404. Bypassing the whitelist is a valid report.
- **Rate limiting**: with `TAIKO_PUBLIC=1`, requests are limited per IP via `X-Forwarded-For` with a global concurrency cap. Bypassing the per-IP limit or the concurrency cap is a valid report.
- **The online service's `?sharecode=` gate** is provided by the outer hosting gateway, not by `serve.py`; self-hosted deployments should add access control at the reverse proxy (see [DEPLOY.md](DEPLOY.md)).
- **Frontend and data**: XSS, injection, malicious dataset content executing script, or pages loading external resources that leak visitor data are all valid reports.

## Please do not send

- Your own or anyone else's real osu! credentials, passwords, tokens or personal score database
- Real attacks against others or large-scale scanning
