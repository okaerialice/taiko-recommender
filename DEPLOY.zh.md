# 部署与迁移（脱离当前托管环境）

English version: [DEPLOY.md](DEPLOY.md)

这个项目由三部分组成，依赖关系很清楚：

| 部分 | 跑在哪 | 依赖当前 harness 托管？ |
| --- | --- | --- |
| 公开推荐池 + 个人页静态前端 | GitHub Pages（`pages.yml`） | 否（但个人页查询默认走 `api-config.js` 指向的在线分析服务） |
| 在线个人分析服务（`serve.py`） | 当前 agent harness 的托管环境，示例地址 `https://taiko-personal.app.workbuddy.host` | **是** |
| 便携版 exe / 本地 `python serve.py` | 用户本机 | 否（exe 自带后端；未配凭据时会转发到上面那个在线服务） |
| 数据集月度重建（`rebuild-dataset.yml`） | GitHub Actions + 仓库 Secrets | 否 |

所以，如果哪天不再使用当前 harness，**只有「在线个人分析服务」需要搬家**。GitHub 仓库、Pages、Actions、Releases、osu! OAuth 应用和 Secrets 都留在你自己的账号下，不受影响。

## 先选路线

1. **零运维（推荐给个人使用）**：不搬家，直接用 Release 里的便携版 exe。它自带完整后端和数据同步，不依赖任何在线服务。
2. **继续提供网页直查**：把 `serve.py` 部署到任意能跑常驻进程的地方（VPS、NAS、Render / Railway / Fly.io / Koyeb 等），然后改 `api-config.js` 指向新地址，见下文。
3. **只保留静态推荐池**：什么都不用做；只是 `personal.html` 的在线查询会失效（页面还能打开）。

## 部署 `serve.py`（最小要求）

`serve.py` 只用 Python 标准库，没有 `pip` 依赖，但需要同目录下的静态文件、`data/recommend.json` 和 `scripts/personal_analysis.py`、`scripts/validate_dataset.py`（`serve.py` 会 import 这两个模块）。

**必须配置的环境变量**

| 变量 | 值 | 说明 |
| --- | --- | --- |
| `TAIKO_PUBLIC` | `1` | 开启每 IP 限流 + 全局并发上限，公网部署必开 |
| `OSU_CLIENT_ID` / `OSU_CLIENT_SECRET` | 你的 osu! OAuth 应用凭据 | **一定要配**。不配时 `serve.py` 会自动转发到 `api-config.js` 里的在线服务——那仍然是 harness 托管的那一个 |
| `TAIKO_LANDING` | `personal` | 打开 `/` 直接是个人查询页 |
| `PORT` | 平台分配（默认 `8000`） | `serve.py` 默认读取该变量 |
| `TAIKO_DATA_CACHE_DIR` | 可写目录（建议挂持久卷） | 不设时用用户缓存目录/临时目录，容器重建后会丢缓存（不影响启动，会自动重新同步） |

可选：`TAIKO_RATE_LIMIT`（默认 30 次/60 秒/IP）、`TAIKO_MAX_CONCURRENCY`（4）、`TAIKO_CACHE_TTL`（600）、`TAIKO_DATA_SYNC` / `TAIKO_DATA_SYNC_URLS` / `TAIKO_DATA_SYNC_INTERVAL`、`TAIKO_PUBLIC_API` / `TAIKO_PUBLIC_SHARECODE`。

**启动命令**

```bash
python3 serve.py --host 0.0.0.0 --landing personal --public --no-open
```

- `--host 0.0.0.0` 必须加（默认只监听 `127.0.0.1`）；`--no-open` 必须加，否则会尝试开浏览器
- 凭据也可以改用 `--secret /path/to/config.json`
- 平台必须支持**长驻 HTTP 进程**；单次 `/api/analyze` 可能要访问 osu! API 数秒到十几秒，反向代理/平台的读超时请调到 ≥ 60 秒（serverless 短超时函数不合适）
- 健康检查用 `GET /api/health`，期望 `"mode":"public"`、`"credentials":true`；数据集同步状态看 `dataSync`
- 防火墙/安全组只需放行 443（由反向代理终结 TLS），不要直接暴露 8000

**布局示意**

```
/opt/taiko-personal/
├── serve.py
├── index.html  personal.html  personal-en.html
├── styles.css  app.js  personal.js  api-config.js
├── data/recommend.json
└── scripts/personal_analysis.py  scripts/validate_dataset.py
```

## 访问控制：先看清楚 `serve.py` 自己做了什么

- `serve.py` **不校验 `sharecode`**，响应头是 `Access-Control-Allow-Origin: *`。当前 `?sharecode=...` 门禁是 harness 托管网关提供的，不是 `serve.py` 的能力
- `serve.py` 自带的防护是：静态文件白名单、`TAIKO_PUBLIC=1` 下的每 IP 限流 + 并发上限
- 也就是说，搬到新地方后，**只要知道地址的人都能调 `/api/analyze`**（受限流约束，消耗的是你的 osu! OAuth 客户端配额）
- 想保留「只有拿链接的人能用」的效果，要自己在反向代理/网关层加一层：例如 Cloudflare Zero Trust、Caddy `basic_auth`、Nginx 校验 `?sharecode=` 后种 Cookie，或只让 Pages 的 `/api/` 走一个带校验的代理
- `X-Forwarded-For` 必须由可信反向代理设置并**覆盖**客户端传入值，否则所有人共用一个限流桶（30 次/分钟变成全站瓶颈）

## 示例 A：Docker + PaaS（Render / Railway / Fly.io / Koyeb 等）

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

- 平台设置：环境变量填 `OSU_CLIENT_ID`、`OSU_CLIENT_SECRET`（`PORT` 由平台注入，`serve.py` 自动读取）；健康检查路径 `/api/health`；如果平台要求固定监听端口，确认没有残留进程占用它
- 免费层可能会休眠/冷启动；容器重启后缓存目录会重置，数据同步在启动时自动重新拉取（失败则回退内置快照）

## 示例 B：自己的 VPS（systemd + Caddy）

`/etc/systemd/system/taiko-personal.service`：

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

`/etc/taiko-personal.env`（`chmod 600`）：

```ini
TAIKO_PUBLIC=1
TAIKO_LANDING=personal
OSU_CLIENT_ID=...
OSU_CLIENT_SECRET=...
TAIKO_DATA_CACHE_DIR=/var/lib/taiko-personal
```

Caddy（自动 HTTPS，并自动设置/覆盖 `X-Forwarded-For`）：

```caddyfile
taiko.example.com {
    reverse_proxy 127.0.0.1:8000
}
```

## 切换到新服务

1. 先在新地址上测通：`/api/health` 显示 `mode=public`、`credentials=true`；`/api/analyze?uid=villkiss520` 返回 `"ok": true`
2. 改 `api-config.js`：
   ```js
   window.TAIKO_PUBLIC_API = "https://你的新域名";
   window.TAIKO_PUBLIC_SHARECODE = "";   // 如果新网关不校验 sharecode 就留空
   ```
3. 推送 `main`，`pages.yml` 自动重新部署 Pages；`personal.html` 里 `api-config.js?v=...` 的版本参数顺手加 1，避免访客被 Pages 10 分钟缓存命中旧配置
4. 更新 `README.md` / `README.zh.md` 顶部的在线入口链接；如果还有别处（推广文案、书签）指向旧地址，一并替换
5. 便携版 exe 内嵌了旧的 `api-config.js`，需要用 `build_portable.py` 重新打包发布（旧版 exe 自带后端，不受影响）
6. 回滚：把 `api-config.js` 改回去即可；新后端独立运行，不影响 GitHub Pages 静态池

## 数据同步

- `serve.py` 启动时和运行期间（默认每 6 小时）会从 `TAIKO_DATA_SYNC_URLS` 拉取最新 `recommend.json`，按 `generatedAt` 择优（外置 `data/recommend.json` > 缓存 > 内置快照），失败自动回退
- 默认同步源是本仓库的 Pages 与 raw GitHub 地址；如果你 fork 了仓库并沿用月度重建，把 `TAIKO_DATA_SYNC_URLS` 改成自己仓库的两个地址（逗号分隔）
- 完全离线部署可设 `TAIKO_DATA_SYNC=0`，只用手上的 `data/recommend.json`
- 响应里的 `dataSync.lastResult` / `lastSuccess` / `lastError` 可直接用来排查

## 迁移后自检

```bash
# 公开模式 + 凭据 + 数据版本
curl -s https://你的新域名/api/health

# 正常查询（某位真实玩家）
curl -s "https://你的新域名/api/analyze?uid=villkiss520" | head -c 200

# 敏感文件必须 404
for f in config.json scripts/build_dataset.py tests/test_serve.py .gitignore; do
  echo -n "$f -> "; curl -s -o /dev/null -w "%{http_code}\n" "https://你的新域名/$f"
done
```

限流验证（用随机 uid，避免命中缓存）见 `README.zh.md` 的「上线前自检清单」（`README.md` 为同内容的英文版）。
