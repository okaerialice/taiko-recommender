# 刷图推荐 · osu!taiko

[English](README.md) | **中文**

## 局限性（先看这里）

- **面向高段位玩家**：个人分析主要服务冲击高 PP、突破个人 Top100 的选图场景。任意公开账号都能查，但拟合出的舒适星数低于 `5.0★` 时结果偏挑战向，页面会额外提醒并建议调低星级上限。
- **候选池是抽样，不是全量**：320 张 ranked taiko 谱面 × 8 种 Mod = 2,560 条（200 张最常玩 + 120 张高星分层补充：7.2–8.2★ 交叉区间与 >8.2★ 区间按游玩次数挑选），每月重建；新图或冷门图可能不在池中。
- **PP 与存活率是公开 API 估算**：预计 PP 按 osu!lazer 的 TaikoPerformanceCalculator 公式、全连 + 97% 基准准确率计算；公开 attributes 不返回 `rhythm_difficulty` / `consistency_factor`，因此不做节奏/一致性惩罚（系数取 1.0）。`passRate` 是未区分 Mod 的社区通过率（小样本平滑）。两者都不等于你的实际得分。
- **个人预测是启发式规则，不是训练出来的模型**：公开站用公开 Top100 拟合舒适点（普通池与 DT/NC/HT 改速池分开拟合，使用改速曲线时不再额外扣 DT 惩罚；普通池不足 5 条时回退为全 Top100 中位准确率与 75 分位星数），再按星级与 Mod 扣减，并用正态近似估算破纪录概率（σ = 预测 PP 的 15%）。高段位 ML 实验未在公开站启用；结果不保证成真，未游玩的谱面显示 `—`。
- **世界前列玩家的净增益趋近 0 属预期**：osu! Top100 按 0.95 加权衰减，榜首玩家的 Top100 又高又密，新成绩必须超过第 100 名（常在 1,100 PP 以上）才能改变总分，加权边际增益必然很小。高星补充池与随段位放宽的通过率门槛（高段位从 25% 线性降到 5%）用于让这些冲榜目标可见；当可达候选的期望净提升都低于 1 PP 时，页面默认改为按「预测 PP」排序，并在表格上方说明净提升为 0 的原因，而不是把全 0 当作有效推荐。
- **只覆盖 8 种 Mod 组合**：NM、HD、HR、DT、HD+HR、HD+DT、HR+DT、HD+HR+DT。不含其他 Mod、自定义速率、多人/回放分析，也不提供自动下载谱面。
- **需要公开账号**：不登录、不请求个人 OAuth；成绩私密或不存在的账号无法查询。
- **共享配额与缓存**：托管版零配置查询共用一个 osu! OAuth 客户端，每 IP 限流 30 次/分钟、并发上限 4、缓存 10 分钟；结果最多可能滞后 10 分钟，高峰期可能被限流。自托管或便携版可用自己的 OAuth 客户端。
- **托管与平台限制**：GitHub Pages 只提供静态文件，在线查询依赖在线分析服务（当前跑在 agent harness 托管环境，迁移步骤见 [DEPLOY.zh.md](DEPLOY.zh.md)）；便携版只有 Windows x64；自托管需要自己的 osu! OAuth 应用（免费）和一个常驻进程。
- **翻译可能滞后**：中文是主要撰写语言，英文页面与文档可能落后于最新数据或功能。

## 形态

一个面向 osu!taiko 的**公开静态推荐站**，交互范式参考 AlphaOSU，但前端与数据层完全独立重写，不依赖其代码或闭源 API，因此没有许可证风险。

- 公开推荐池与个人查询页均支持**中英双语**：顶部/导航栏旁 `中文 / EN` 一键切换（`localStorage` 记忆，`?lang=en` 可直接分享英文页）
- 公开推荐池是纯静态 HTML / CSS / JS，数据全部来自 `data/recommend.json`，托管在 GitHub Pages，推送 `main` 即自动部署（`.github/workflows/pages.yml`）
- **个人分析（输入 ID 直接查）**：`personal.html` 支持输入 osu! 用户名/ID 立即查询，访客**无需登录、无需注册 OAuth 应用、无需填 Client Secret**
- `serve.py` 提供同源 `/api/analyze`：配了本地凭据就走本地计算；没配凭据时自动代理到 `api-config.js` 配置的在线分析服务。GitHub Pages 等纯静态环境则由前端直接调用在线分析服务（跨域携带 `sharecode`）

## 快速入口（零配置）

- **在线个人查询（打开首页即输入 ID）**：<https://taiko-personal.app.workbuddy.host/?sharecode=QOVHRNWYLQ>
  - 注意：分享时请带完整链接（含 `?sharecode=...`）；首次打开后浏览器会种下 Cookie，站内跳转无需再带参数
- **GitHub Pages 个人查询（中文）**：<https://okaerialice.github.io/taiko-recommender/personal.html>（自动连接在线分析接口）
- **English version（英文版）**：
  - <https://okaerialice.github.io/taiko-recommender/personal-en.html>（自动跳转英文版）
  - 或在个人查询页导航栏旁点 **`中文` / `EN`** 一键切换；也可在任意链接后加 `&lang=en` / `?lang=en`（会自动记忆选择）
  - 带 ID 分享示例：<https://okaerialice.github.io/taiko-recommender/personal.html?lang=en&uid=villkiss520>

## 界面预览

个人分析（英文界面，右上角/导航旁可切中文）：

![个人画像与过滤面板](assets/screenshot-profile-en.png)

![个性化推荐表：预测 PP、破纪录概率与 Top100 提升](assets/screenshot-table-en.png)

公开推荐池：

![公开推荐池首页](assets/screenshot-pool.png)

品牌图标见 `assets/icon-512.png` / `assets/icon-256.png`（Pages 同步发布到 `https://okaerialice.github.io/taiko-recommender/assets/...`）。

## 本地预览

因为 `app.js` 使用 `fetch('data/recommend.json')`，需通过 HTTP 打开（直接双击 `index.html` 不行）：

```bash
python serve.py              # 启动 http://127.0.0.1:8000（默认落地页为公开推荐池）
python serve.py --landing personal  # 以「个人分析」作为 / 落地页
python serve.py --port 9000  # 换端口；端口被占用会自动顺延（默认读取 PORT 环境变量）
python serve.py --no-open    # 只起服务，不开浏览器
```

`serve.py` 只用 Python 标准库，带 `Cache-Control: no-store`，并且有**静态文件白名单**：只有页面、JS/CSS 与 `data/recommend.json` 能被 HTTP 访问，`config.json`、`.py` 源码、`.git`、点文件等一律返回 404。

## Windows 便携版（免安装 exe）

不想装 Python 的 Windows 用户可以直接从 [GitHub Releases](https://github.com/okaerialice/taiko-recommender/releases) 下载便携压缩包：

- 解压后双击 `taiko-personal.exe`（个人查询版）：自动启动本地服务并**直接打开个人分析页面**
- **零配置直接查**：默认通过在线分析服务读取 osu! 公开数据（无需 `config.json`），也可以直接查任何玩家的 ID
- **可选的纯本地模式**：高级用户若想完全脱离在线服务，把 `config.example.json` 复制为 `config.json` 放到 exe 同目录并填入自己的 `clientId` / `clientSecret` 即可；程序本身绝不内置真实密钥
- 源码运行同样支持自动读取同目录 `config.json`（优先级：`--secret` > 环境变量 > 同目录 `config.json`）
- **数据自动同步**：启动时（以及运行期间每 6 小时）从 GitHub Pages / raw GitHub 拉取最新 `data/recommend.json` 到本机缓存（Windows 默认 `%LOCALAPPDATA%\taiko-personal\`），并与外置文件、内置快照按 `generatedAt` 比较自动选用最新的一份；下载内容会先用与 CI 相同的校验器校验，失败/离线自动回退，不影响使用（`TAIKO_DATA_SYNC=0` 可关闭）

### 自行构建便携版

便携版由 `taiko-personal.spec`（PyInstaller）定义，`build_portable.py` 是封装好的构建入口：

```bash
python -m pip install pyinstaller
python build_portable.py            # 产出 dist/taiko-personal.exe
python build_portable.py --zip --tag v0.4.0   # 同时打出可上传的 zip
```

- spec 把静态页面与 `data/recommend.json` 一并打进单文件 exe；`config.json` 与外部 `data/recommend.json` 运行时从 exe 同目录读取，因此**真实凭据永远不会被打包进产物**
- 构建后先本地验证：`dist/taiko-personal.exe --no-open --port 8000`
- `build_portable.py --zip` 会把 `config.example.json` 与 README 一并放进 zip，方便用户参考配置

## 个人分析（在线 + 本地均可用）

`personal.html` 仿 AlphaOSU 的 pp-recommend 交互：输入 osu! 用户名或 ID → 展示账号画像与个性化推荐表。

接口选择顺序（自动完成，用户无感）：

1. 同源 `/api/health` 显示已配凭据 → 直接用本地 API 计算
2. 同源 `/api/health` 无凭据但配置了 `TAIKO_PUBLIC_API` → 同源代理到在线服务（失败再回退跨域直连）
3. 纯静态页面（如 GitHub Pages）→ 直接用 `api-config.js` 中的 `TAIKO_PUBLIC_API` + `TAIKO_PUBLIC_SHARECODE` 跨域请求在线服务

自托管完整本地 API（可选）：

```bash
python serve.py --secret D:/path/to/config.json     # config.json: {"clientId": "...", "clientSecret": "..."}
# 或：export OSU_CLIENT_ID=... OSU_CLIENT_SECRET=... && python serve.py
# 浏览器打开 http://127.0.0.1:8000/personal.html
```

服务端保护：在线/公开模式（`--public` 或 `TAIKO_PUBLIC=1`）开启按 IP 限流（默认每分钟 30 次）与并发上限（默认 4）；查询结果在内存缓存 10 分钟（`TAIKO_CACHE_TTL` 可调），「立即同步 osu! 数据」带 `refresh=1` 绕过缓存强制拉取最新成绩。

- 输入 osu! 用户名或数字 ID 均可；通过 client credentials 读取 osu! 公开资料与 Taiko Top100，在内存中计算后返回，不落盘保存个人成绩
- **画像拟合**：普通池（非 DT/NC/HT）Top100 的中位准确率/星数作为「舒适点」；每高 1★ 扣 2.2%，Mod 惩罚叠加（DT 扣 1.2%、HD 扣 0.8%、HR 扣 1.5%），下限 80%
- **预测 PP**：用 `taiko_pp`（全连假设）按预测准确率重算，公式输入 `od / totalHits / monoStamina` 取自 `data/recommend.json` 条目
- **净提升 `gain`**：把预测 PP 插入 Top100（`0.95ⁿ` 加权求和）前后之差；PP/h = 预测 PP ÷ 预计时长（DT 缩短 1.5×）
- **门控**：Modded★ ≤ 舒适点 + 1.15★ 且社区通过率 ≥ 25%；「只看可达候选」开关默认开启，关闭后可查看全部
- **效率排序与展示**：个人推荐表新增 `PP / 小时` 列（预测 PP ÷ 预计时长，DT 缩短 1.5×），排序下拉支持按 `PP / 小时` 排序
- 历史分析账号只存在浏览器 `localStorage`；凭据由 `--secret` 或环境变量传入，`serve.py` 不保存也不返回凭据；`config.json` 已在 `.gitignore` 中
- **「过滤谱面」面板**（参照 AlphaOSU 过滤面板的功能，样式沿用本站的暗色体系）：
  - 搜索谱面（名称 / id / 版本）
  - 上榜概率双滑块（0–100%，口径为社区通过率 `passRate`）
  - 难度星级双滑块（范围随数据自动定界）
  - 隐藏游玩过的谱面（按公开 Top100 中出现的谱面判断，非 Top100 的旧成绩无法识别）
  - 只看可达候选开关（默认开；Modded★ ≤ 舒适点 + 1.15★ 且通过率 ≥ 25%，可关闭查看全部）
  - Mod 组合复选框（NM / HD / HR / DT / HD+HR / HD+DT / HR+DT / HD+HR+DT 共 8 种，按所选组合精确取并集）与排序依据（PP 提升潜力 / PP 提升（破纪录）/ 预测 PP / 破纪录概率 / 上榜概率 / 难度星级）
  - 「立即同步 osu! 数据」按钮：带 `refresh=1` 绕过服务端缓存，重新拉取该用户的最新公开资料与 Top100 并重算
- 局限：全连假设偏乐观、未计 miss 与手感波动，准确率是 Top100 的外推——只作选图参考，不是真实成绩预测

## 界面

暗色画布 + 巨型标题 + Bento 概览的编辑风界面，全部使用系统字体、无外部依赖、不使用 `backdrop-filter` / `blur()`：

- 顶部品牌、章节锚点、**`中文 / EN` 语言切换**、**性能模式**开关（`localStorage` 记忆；帧率偏低或开启省流/减少动态效果时自动切换，关闭噪点、光晕、走马灯与动画）；公开池与个人页全部文案与动态表格/图表均随语言切换即时刷新
- Hero 概览 + 关键词跑马灯
- `01 池子概览`：Bento 指标卡（候选数、最高 PP/h、平均存活率、条目数、基准准确率）
- `02 筛选与排序`：模式分段、Mod 组合多选标签（NM/HD/HR/DT/HD+HR/HD+DT/HR+DT/HD+HR+DT 共 8 种，按所选组合标签取并集，如选 HD 不含 HD+HR）、难度区间双滑块（范围随数据自动定界）、最低存活率、排序依据、一键重置
- `03 收益 × 难度`：手写 SVG 散点图（横轴定数、纵轴 PP/h、按 Mod 着色，悬停查看详情）
- `04 推荐谱面`：表格展示（存活率条、预计 PP、PP/h、时长），点击标题跳转 osu! 页面
- `05 这些数字怎么来的？`：可展开的方法口径与隐私说明

## 部署配置（自己托管时必读）

> 要把在线个人分析服务迁到别的平台（或不再使用当前 harness 托管），见 [DEPLOY.zh.md](DEPLOY.zh.md)：环境要求、Docker / VPS 示例、`api-config.js` 切换与迁移后自检。

`serve.py` 既是本地预览服务器，也可以直接当线上服务跑。**公开部署前请完整读这一节**——几个开关漏配会让防护静默失效。

### 环境变量

| 变量 | 默认值 | 作用 | 漏配的后果 |
| --- | --- | --- | --- |
| `TAIKO_PUBLIC` | 未设置（= 非公开模式） | 开启公开模式：**启用每 IP 限流与全局并发上限** | **最严重**：漏配则限流完全不生效，共享的 osu! OAuth 客户端可被任意刷 |
| `TAIKO_RATE_LIMIT` | `30` | 每 60 秒窗口内每 IP 最多查询次数 | 默认值已足够，一般无需调整 |
| `TAIKO_MAX_CONCURRENCY` | `4` | 同时进行的 osu! API 查询数上限 | 过高可能触发 osu! API 限速 |
| `TAIKO_CACHE_TTL` | `600` | 查询结果内存缓存秒数 | 缓存命中**不消耗限流配额**（也不打 osu! API），调小会放大上游压力 |
| `TAIKO_LANDING` | `index` | 落地页（`index` 公开推荐池 / `personal` 个人分析） | 便携版 exe 默认为 `personal` |
| `TAIKO_DATA_SYNC` | `1` | 启动时/定时从 GitHub 拉取最新数据集快照（`0` 关闭） | 关闭后只用手动/内置数据 |
| `TAIKO_DATA_SYNC_URLS` | Pages + raw GitHub 两个地址 | 逗号分隔的同步源，按顺序尝试 | 自定义镜像/测试用 |
| `TAIKO_DATA_SYNC_TIMEOUT` / `TAIKO_DATA_SYNC_INTERVAL` | `4` 秒 / `21600` 秒 | 单次同步总超时 / 后台刷新间隔（0 关闭定时） | 便携版启动最多等待约 4 秒 |
| `TAIKO_DATA_CACHE_DIR` | `%LOCALAPPDATA%\taiko-personal`（Linux `~/.cache/taiko-personal`） | 同步数据集缓存目录 | 不可写时回退系统临时目录 |
| `OSU_CLIENT_ID` / `OSU_CLIENT_SECRET` | 无 | osu! OAuth 客户端凭据 | 未配置时自动转发到 `api-config.js` 里的在线服务 |
| `TAIKO_PUBLIC_API` / `TAIKO_PUBLIC_SHARECODE` | 读 `api-config.js` | 在线分析服务地址与 sharecode | 无则本地页面无法零配置查询 |

命令行等价开关：`--public`（同 `TAIKO_PUBLIC=1`）、`--secret <config.json>`、`--landing`、`--port`、`--host`、`--no-open`。

### 必须部署在可信反向代理之后

限流按 **客户端 IP** 分桶，IP 取自：

```python
client_ip = self.headers.get("X-Forwarded-For", "").split(",")[0].strip() or self.client_address[0]
```

- ✅ 前面有可信反代（Nginx / Caddy / Cloudflare / 网关）**且已正确设置 `X-Forwarded-For`** → 每个访客独立分桶，符合预期
- ❌ 直接暴露公网、没有可信代理 → 所有人共用一个桶，30 次/分钟会变成**全局**瓶颈，一人用满所有人被挡
- ❌ 前面有代理但**不转发 `X-Forwarded-For`** → 同上，退化为全局桶
- ⚠️ 若代理可以任意伪造该头，请在代理层覆盖而非透传客户端原值

### 分享凭证（sharecode）是有意公开的

`api-config.js` 里的 `TAIKO_PUBLIC_SHARECODE` 是**故意公开**的访问凭证——设计目标就是「任何人输入 osu! ID 都能查，无需注册 OAuth 应用」。它不是秘密，因此：

- 仓库里明文写出是符合设计的，无需隐藏
- `serve.py` 自带的服务端防护是 **`TAIKO_PUBLIC=1` 下的每 IP 限流 + 并发上限**；它本身**不校验 sharecode**，响应头为 `Access-Control-Allow-Origin: *`
- 当前示例地址的 `?sharecode=...` 门禁由最外层网关（agent harness 托管环境）提供；自己托管时如需同等门禁，请在反向代理层实现（Nginx / Caddy / Cloudflare Access 等），否则知道地址的人都能调用 `/api/analyze`（仍受限流约束）
- `curl` 等命令行调用不受 CORS 约束，这是公开服务的既定行为
- 如需转为私有部署，把 `api-config.js` 中的地址与 sharecode 换掉，并给 `serve.py` 配自己的 `--secret`；步骤见 [DEPLOY.zh.md](DEPLOY.zh.md)

### 上线前自检清单

```bash
# 1) 公开模式必须生效（返回 mode=public）
curl -s http://127.0.0.1:8000/api/health
#   期望：{"ok":true,...,"mode":"public","credentials":true}

# 2) 限流必须生效：连续请求 31 次，第 31 次应返回 429
for i in $(seq 1 31); do
  curl -s -o /dev/null -w "%{http_code}\n" "http://127.0.0.1:8000/api/analyze?uid=$$RANDOM"
done | sort | uniq -c
#   期望：出现 429

# 3) 静态白名单必须挡住敏感文件（均应 404）
for f in config.json scripts/build_dataset.py tests/test_serve.py .gitignore; do
  echo -n "$f -> "; curl -s -o /dev/null -w "%{http_code}\n" "http://127.0.0.1:8000/$f"
done
```

> **注意 2 的两个坑**：
> - 必须用**不同的 uid**（`$$RANDOM`）。缓存命中会在限流检查之前直接返回，用同一个 uid 反复请求测不出限流。
> - 限流在**转发路径上同样生效**——即使本机没配凭据、`/api/analyze` 走的是转发到在线服务的分支，限流照样触发。因此自检不需要真实凭据也能测出 429。

### 已修复的限流绕过（历史行为）

早期版本的限流逻辑写在 `analyze_user()` 内部，而**没有本地凭据时会走 `proxy_analyze()` 转发分支**——该分支不经过限流，导致无凭据的部署可无限转发到线上服务。现已把限流上移到请求处理层，两条路径统一受保护，并由 `tests/test_serve.py` 的 `test_rate_limit_applies_to_proxy_path` 锁定该行为。

### GitHub Pages（纯静态）

`pages.yml` 只发布静态资源本身（7 个根目录静态文件 + `data/recommend.json` + `assets/*.png` 图片，不含 `tests/`、`scripts/`、`serve.py`、两个 README）。纯静态环境没有后端，个人分析走 `api-config.js` 里的在线服务（跨域 + sharecode）。

## 数据生成

`scripts/build_dataset.py` 只使用 osu! API v2 的 **client credentials（公开端点）** 与 Python 标准库，不接触个人 OAuth 凭据或成绩库：

```bash
export OSU_CLIENT_ID=...
export OSU_CLIENT_SECRET=...
python scripts/build_dataset.py --limit 200 --hard-limit 120   # 完整构建约 45 分钟；当前 data/recommend.json 为 320 张谱面 × 8 组合 = 2,560 条
```

- `--limit` 是最常玩池的谱面数（每张产出 8 种 Mod 组合：NM/HD/HR/DT/HD+HR/HD+DT/HR+DT/HD+HR+DT）；`--limit 50` 约 7 分钟、`--limit 500` 约 80 分钟
- `--hard-limit`（默认 `120`，`0` 关闭）按难度分层补充高星谱面：60% 取自基础星数 7.2–8.2★ 区间（其 Mod 组合覆盖 9.5–11.5★），其余取自 >8.2★ 区间，按 `sort=difficulty_desc` 确定性扫描后在各区间内按游玩次数挑选，并要求满足 `--min-plays`
- `--reuse-existing` 复用 `--output` 中已有的谱面 × Mod 条目，只对新谱面请求 attributes（每 10 张写一次可断点续跑的 `.partial` 检查点），适合本地增量重建
- 凭据也可用 `--client-id` / `--client-secret` 传入；根目录 `config.example.json` 只是字段模板，脚本不会自动读取它
- 当前 `data/recommend.json`（2026-12-30 生成）：320 张 ranked taiko 谱面 × 8 Mod 组合 = 2,560 条（200 张最常玩 + 120 张高星补充），全池社区整体通过率 22.2%

### 数据集自动重建（GitHub Actions）

`.github/workflows/rebuild-dataset.yml` 负责定期重建候选池：

- **触发**：每月 1 日 03:00 UTC 定时运行，也可在 GitHub Actions 页面手动 `Run workflow`（可填 `limit` 默认 `200`、`hard_limit` 默认 `120`；按 1.05 秒请求间隔，完整 320 张构建约需 45–50 分钟）
- **流程**：`scripts/build_dataset.py --limit 200 --hard-limit 120` → `scripts/validate_dataset.py` → `python -m unittest discover -s tests` → 若 `data/recommend.json` 有变化则由 `github-actions[bot]` 提交并推送，并显式调用 `gh workflow run pages.yml` 触发 Pages 部署（用 `GITHUB_TOKEN` 推送不会自动触发 `on: push` 工作流；无变化不提交）
- **所需 Secrets**：在仓库 **Settings → Secrets and variables → Actions** 添加 `OSU_CLIENT_ID` 与 `OSU_CLIENT_SECRET`（只调用 osu! 公开 client-credentials 端点，不接触用户成绩或个人 OAuth）；未配置时工作流会给出明确报错并退出
- 本地手动重建仍可按上文命令执行，生成的 `data/recommend.json` 通过校验后直接提交即可
- **客户端同步**：`serve.py` 会在启动和运行期间自动拉取最新快照，所以 Pages 更新后，v0.4.0+ 便携版和重新部署过的在线服务无需再手动换数据；更新 `serve.py` 代码本身仍需重新发布便携版/重新部署在线服务

### 公开统计口径

- **谱面池**：`/beatmapsets/search` 中的 ranked osu!taiko 谱面——`--limit` 张最常玩谱面（`sort=plays_desc`，保证社区样本量）加上 `--hard-limit` 张高星分层补充（`sort=difficulty_desc` 扫描，60% 取自基础 7.2–8.2★ 区间、其余 >8.2★，各区间按游玩次数优先且至少 `--min-plays` 次游玩）。
- **Modded 星数**：对每张谱面的 8 个 Mod 组合（NM、HD、HR、DT、HD+HR、HD+DT、HR+DT、HD+HR+DT，API `mods` 传 acronym 数组如 `["HD","HR"]`）分别调用 `POST /beatmaps/{id}/attributes`，使用真实的 `star_rating`、`max_combo` 与 `mono_stamina_factor`。
- **存活率 `passRate`**：来自谱面公开统计 `passcount / playcount` 的社区聚合通过率，按全池通过率做小样本平滑（`--prior-plays` 默认 50）。公开 API 不提供分 Mod 通过次数，因此这是全 Mod 综合值；`--min-plays`（默认 50）以下的谱面不纳入。
- **预计 PP `netPP`**：移植 osu!lazer 开源的 `TaikoPerformanceCalculator`（难度版本 20260706）公式，按「全连 + 基准准确率（`--reference-accuracy`，默认 0.97）」与公开 Modded 属性估算单次游玩 PP。公开 attributes 接口返回 `mono_stamina_factor`（已采用），但不返回 `rhythm_difficulty` / `consistency_factor`，因此不做节奏惩罚、`consistency_factor` 取 1.0，结果是**可解释的公开口径估算**，不等于任何玩家的实际得分。
- **PP/h `ppPerHour`**：`netPP ÷ 预计游玩时长（小时）`，DT 按 1.5 倍速缩短时长。
- 接口限速约 60 次/分钟，脚本默认每次请求间隔 1.05 秒（`--pace` 可调）；`--limit 200` 约需 30 分钟，完整 320 张构建约 45–50 分钟（每张谱面 8 次 attributes 请求）。

输出字段：`generatedAt`、`notice`、`items[]`（`id/title/star/mods/lengthSec/gameMode/passRate/netPP/ppPerHour/note/url/od/totalHits/monoStamina`），其中 `netPP` 表示「预计单次 PP」（为兼容前端保留字段名）；`od / totalHits / monoStamina` 是 `taiko_pp` 的输入，保留下来供本地个人分析按玩家准确率重算 PP。任何个人 OAuth 凭据或成绩数据库都**不得**进入本公开仓库。

## 测试与校验

```bash
python -m unittest discover -s tests -v   # 80 项标准库单测
python scripts/validate_dataset.py         # 单独校验 data/recommend.json
```

- `tests/test_build_dataset.py`（20 项）不依赖第三方库：覆盖 `taiko_pp`（单调性、HD 加成、无效输入）、`smoothed_pass_rate`（平滑与边界）、`beatmap_title`、`estimate` 字段与 `ppPerHour` 派生公式、`search_ranked_taiko` / `search_hard_taiko` / `fetch_beatmaps` / `fetch_attributes`（mock HTTP 分页与参数）、`--reuse-existing` 增量复用、数据校验器对坏数据的检测、页面只引用本地静态资产、公开池首页双语字典与切换钩子
- `tests/test_personal_analysis.py`（31 项）覆盖个人分析：准确率拟合/门控/改速曲线与 Top100 回退、动态通过率门槛、建议排序、`gain_for_break` / `break_probability` 公式、`currentPP` 与未游玩图口径、数据缺 `od/totalHits` 时拒绝计算、localStorage 凭据读取助手、PP/h 排序与列、高段位使用提醒
- `tests/test_serve.py`（18 项）覆盖服务端：静态白名单拒绝 `config.json` / 源码 / 点文件 / 路径穿越（`%2e%2e`）、`/api/health` 与 `/api/analyze` 路由、公开模式限流与并发上限，以及数据集自动同步（写入缓存、相同快照跳过、非法/旧快照拒绝、多源回退、超时预算、断网回退、损坏缓存忽略）
- `tests/test_packaging.py`（11 项）覆盖打包与发布：spec 必须包含全部静态文件且不含凭据、Pages 只发布 `_site` 暂存目录、`serve.py` / `tests/` / `scripts/` 不会被公开、`assets/` 只允许 PNG 图片、页面引用的本地资源都在暂存清单内、数据集自动重建 workflow 只走 Secrets 无硬编码凭据
- `scripts/validate_dataset.py` 校验 `data/recommend.json`：必填字段、取值范围、`ppPerHour` 与 `netPP`/时长自洽、URL 格式、重复 `(id, mods)`；可直接用于本地或 CI
- `.github/workflows/pages.yml` 在部署前执行这组测试与校验，坏数据不会上线

## 隐私与许可

- 本站不收集访客数据，不请求任何 osu! 用户授权
- 本项目代码采用 MIT 许可；与 AlphaOSU 上游仓库无代码复用关系
