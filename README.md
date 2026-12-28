# 刷图推荐 · osu!taiko

一个面向 osu!taiko 的**公开静态推荐站**，交互范式参考 AlphaOSU，但前端与数据层完全独立重写，不依赖其代码或闭源 API，因此没有许可证风险。

## 形态

- 纯静态 HTML / CSS / JS，无后端、无数据库、无登录、无 Cookie
- 数据全部来自 `data/recommend.json`，随仓库公开
- 托管在 GitHub Pages，推送 `main` 即自动部署（`.github/workflows/pages.yml`）

## 本地预览

因为 `app.js` 使用 `fetch('data/recommend.json')`，需通过 HTTP 打开：

```bash
python -m http.server 8000
# 浏览器打开 http://127.0.0.1:8000
```

## 交互

- 模式（按数据中实际存在的模式自动启用）、Mod 多选
- 难度区间、最低存活率、排序依据（PP/h、预计 PP、存活率、星数）
- 概览指标 + 推荐列表，点击谱面跳转 osu! 页面
- 「数据说明」弹窗解释指标口径

## 数据生成

`scripts/build_dataset.py` 只使用 osu! API v2 的 **client credentials（公开端点）** 与 Python 标准库，不接触个人 OAuth 凭据或成绩库：

```bash
export OSU_CLIENT_ID=...
export OSU_CLIENT_SECRET=...
python scripts/build_dataset.py --limit 200
```

### 公开统计口径

- **谱面池**：`/beatmapsets/search` 中的 ranked osu!taiko 谱面，按 `--sort`（默认 `plays_desc`，保证社区样本量）分页获取。
- **Modded 星数**：对每张谱面的 NM / HD / HR / DT 分别调用 `POST /beatmaps/{id}/attributes`，使用真实的 `star_rating`、`max_combo` 与 `mono_stamina_factor`。
- **存活率 `passRate`**：来自谱面公开统计 `passcount / playcount` 的社区聚合通过率，按全池通过率做小样本平滑（`--prior-plays` 默认 50）。公开 API 不提供分 Mod 通过次数，因此这是全 Mod 综合值；`--min-plays`（默认 50）以下的谱面不纳入。
- **预计 PP `netPP`**：移植 osu!lazer 开源的 `TaikoPerformanceCalculator`（难度版本 20260706）公式，按「全连 + 基准准确率（`--reference-accuracy`，默认 0.97）」与公开 Modded 属性估算单次游玩 PP。公开 attributes 接口返回 `mono_stamina_factor`（已采用），但不返回 `rhythm_difficulty` / `consistency_factor`，因此不做节奏惩罚、`consistency_factor` 取 1.0，结果是**可解释的公开口径估算**，不等于任何玩家的实际得分。
- **PP/h `ppPerHour`**：`netPP ÷ 预计游玩时长（小时）`，DT 按 1.5 倍速缩短时长。
- 接口限速约 60 次/分钟，脚本默认每次请求间隔 1.05 秒（`--pace` 可调）；`--limit 200` 约需 15 分钟（每张谱面 4 次 attributes 请求）。

输出字段：`generatedAt`、`notice`、`items[]`（`id/title/star/mods/lengthSec/gameMode/passRate/netPP/ppPerHour/note/url`），其中 `netPP` 表示「预计单次 PP」（为兼容前端保留字段名）。任何个人 OAuth 凭据或成绩数据库都**不得**进入本公开仓库。

## 隐私与许可

- 本站不收集访客数据，不请求任何 osu! 用户授权
- 本项目代码采用 MIT 许可；与 AlphaOSU 上游仓库无代码复用关系
