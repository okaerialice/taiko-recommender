# 刷图推荐 · osu!taiko

一个面向 osu!taiko 的**公开静态推荐站**，交互范式参考 AlphaOSU，但前端与数据层完全独立重写，不依赖其代码或闭源 API，因此没有许可证风险。

## 形态

- 公开推荐池是纯静态 HTML / CSS / JS，数据全部来自 `data/recommend.json`，托管在 GitHub Pages，推送 `main` 即自动部署（`.github/workflows/pages.yml`）
- **个人分析（输入 ID 直接查）**：`personal.html` 支持输入 osu! 用户名/ID 立即查询，访客**无需登录、无需注册 OAuth 应用、无需填 Client Secret**
- `serve.py` 提供同源 `/api/analyze`：配了本地凭据就走本地计算；没配凭据时自动代理到 `api-config.js` 配置的在线分析服务。GitHub Pages 等纯静态环境则由前端直接调用在线分析服务（跨域携带 `sharecode`）

## 快速入口（零配置）

- **在线个人查询（打开首页即输入 ID）**：<https://taiko-personal.app.workbuddy.host/?sharecode=QOVHRNWYLQ>
  - 注意：分享时请带完整链接（含 `?sharecode=...`）；首次打开后浏览器会种下 Cookie，站内跳转无需再带参数
- **GitHub Pages 个人查询（中文）**：<https://okaerialice.github.io/taiko-recommender/personal.html>（自动连接在线分析接口）
- **English version（英文版）**：
  - <https://okaerialice.github.io/taiko-recommender/personal-en.html>（自动跳转英文版）
  - 或在个人查询页右上角点 **`EN` / `中文`** 一键切换；也可在任意链接后加 `&lang=en` / `?lang=en`（会自动记忆选择）
  - 带 ID 分享示例：<https://okaerialice.github.io/taiko-recommender/personal.html?lang=en&uid=villkiss520>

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

- 顶部品牌、章节锚点、**性能模式**开关（`localStorage` 记忆；帧率偏低或开启省流/减少动态效果时自动切换，关闭噪点、光晕、走马灯与动画）
- Hero 概览 + 关键词跑马灯
- `01 池子概览`：Bento 指标卡（候选数、最高 PP/h、平均存活率、条目数、基准准确率）
- `02 筛选与排序`：模式分段、Mod 组合多选标签（NM/HD/HR/DT/HD+HR/HD+DT/HR+DT/HD+HR+DT 共 8 种，按所选组合标签取并集，如选 HD 不含 HD+HR）、难度区间双滑块（范围随数据自动定界）、最低存活率、排序依据、一键重置
- `03 收益 × 难度`：手写 SVG 散点图（横轴定数、纵轴 PP/h、按 Mod 着色，悬停查看详情）
- `04 推荐谱面`：表格展示（存活率条、预计 PP、PP/h、时长），点击标题跳转 osu! 页面
- `05 这些数字怎么来的？`：可展开的方法口径与隐私说明

## 数据生成

`scripts/build_dataset.py` 只使用 osu! API v2 的 **client credentials（公开端点）** 与 Python 标准库，不接触个人 OAuth 凭据或成绩库：

```bash
export OSU_CLIENT_ID=...
export OSU_CLIENT_SECRET=...
python scripts/build_dataset.py --limit 50     # 约 7 分钟；当前 data/recommend.json 即 50 张谱面 × 8 组合 = 400 条
```

- `--limit` 是谱面数（每张产出 8 种 Mod 组合：NM/HD/HR/DT/HD+HR/HD+DT/HR+DT/HD+HR+DT）；`--limit 200` 约 28 分钟
- 凭据也可用 `--client-id` / `--client-secret` 传入；根目录 `config.example.json` 只是字段模板，脚本不会自动读取它
- 当前 `data/recommend.json`（2026-12-28 生成）：50 张 ranked taiko 谱面 × 8 Mod 组合 = 400 条，社区整体通过率 26.0%

### 公开统计口径

- **谱面池**：`/beatmapsets/search` 中的 ranked osu!taiko 谱面，按 `--sort`（默认 `plays_desc`，保证社区样本量）分页获取。
- **Modded 星数**：对每张谱面的 8 个 Mod 组合（NM、HD、HR、DT、HD+HR、HD+DT、HR+DT、HD+HR+DT，API `mods` 传 acronym 数组如 `["HD","HR"]`）分别调用 `POST /beatmaps/{id}/attributes`，使用真实的 `star_rating`、`max_combo` 与 `mono_stamina_factor`。
- **存活率 `passRate`**：来自谱面公开统计 `passcount / playcount` 的社区聚合通过率，按全池通过率做小样本平滑（`--prior-plays` 默认 50）。公开 API 不提供分 Mod 通过次数，因此这是全 Mod 综合值；`--min-plays`（默认 50）以下的谱面不纳入。
- **预计 PP `netPP`**：移植 osu!lazer 开源的 `TaikoPerformanceCalculator`（难度版本 20260706）公式，按「全连 + 基准准确率（`--reference-accuracy`，默认 0.97）」与公开 Modded 属性估算单次游玩 PP。公开 attributes 接口返回 `mono_stamina_factor`（已采用），但不返回 `rhythm_difficulty` / `consistency_factor`，因此不做节奏惩罚、`consistency_factor` 取 1.0，结果是**可解释的公开口径估算**，不等于任何玩家的实际得分。
- **PP/h `ppPerHour`**：`netPP ÷ 预计游玩时长（小时）`，DT 按 1.5 倍速缩短时长。
- 接口限速约 60 次/分钟，脚本默认每次请求间隔 1.05 秒（`--pace` 可调）；`--limit 200` 约需 15 分钟（每张谱面 4 次 attributes 请求）。

输出字段：`generatedAt`、`notice`、`items[]`（`id/title/star/mods/lengthSec/gameMode/passRate/netPP/ppPerHour/note/url/od/totalHits/monoStamina`），其中 `netPP` 表示「预计单次 PP」（为兼容前端保留字段名）；`od / totalHits / monoStamina` 是 `taiko_pp` 的输入，保留下来供本地个人分析按玩家准确率重算 PP。任何个人 OAuth 凭据或成绩数据库都**不得**进入本公开仓库。

## 测试与校验

```bash
python -m unittest discover -s tests -v   # 48 项标准库单测
python scripts/validate_dataset.py         # 单独校验 data/recommend.json
```

- `tests/test_build_dataset.py` 不依赖第三方库：覆盖 `taiko_pp`（单调性、HD 加成、无效输入）、`smoothed_pass_rate`（平滑与边界）、`beatmap_title`、`estimate` 字段与 `ppPerHour` 派生公式、`search_ranked_taiko` / `fetch_beatmaps` / `fetch_attributes`（mock HTTP 分页与参数）、数据校验器对坏数据的检测、页面只引用本地静态资产
- `tests/test_personal_analysis.py`（23 项）覆盖个人分析：准确率拟合/门控、`gain_for_break` / `break_probability` 公式、`currentPP` 与未游玩图口径、数据缺 `od/totalHits` 时拒绝计算、localStorage 凭据读取助手
- `scripts/validate_dataset.py` 校验 `data/recommend.json`：必填字段、取值范围、`ppPerHour` 与 `netPP`/时长自洽、URL 格式、重复 `(id, mods)`；可直接用于本地或 CI
- `.github/workflows/pages.yml` 在部署前执行这组测试与校验，坏数据不会上线

## 隐私与许可

- 本站不收集访客数据，不请求任何 osu! 用户授权
- 本项目代码采用 MIT 许可；与 AlphaOSU 上游仓库无代码复用关系
