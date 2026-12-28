# 刷图推荐 · osu!taiko

一个面向 osu!taiko 的**公开静态推荐站**，交互范式参考 AlphaOSU，但前端与数据层完全独立重写，不依赖其代码或闭源 API，因此没有许可证风险。

## 形态

- 纯静态 HTML / CSS / JS，无后端、无数据库、无登录、无 Cookie
- 数据全部来自 `data/recommend.json`，随仓库公开
- 托管在 GitHub Pages，推送 `main` 即自动部署（`.github/workflows/pages.yml`）

## 本地预览

因为 `app.js` 使用 `fetch('data/recommend.json')`，需通过 HTTP 打开（直接双击 `index.html` 不行）：

```bash
python serve.py              # 推荐：启动 http://127.0.0.1:8000 并自动打开浏览器
python serve.py --port 9000  # 换端口；端口被占用会自动顺延
python serve.py --no-open    # 只起服务，不开浏览器
```

`serve.py` 只用 Python 标准库，带 `Cache-Control: no-store`，改完 `data/recommend.json` 刷新即可看到最新数据。等价的手动方式：

```bash
python -m http.server 8000
# 浏览器打开 http://127.0.0.1:8000
```

## 界面

暗色画布 + 巨型标题 + Bento 概览的编辑风界面，全部使用系统字体、无外部依赖、不使用 `backdrop-filter` / `blur()`：

- 顶部品牌、章节锚点、**性能模式**开关（`localStorage` 记忆；帧率偏低或开启省流/减少动态效果时自动切换，关闭噪点、光晕、走马灯与动画）
- Hero 概览 + 关键词跑马灯
- `01 池子概览`：Bento 指标卡（候选数、最高 PP/h、平均存活率、条目数、基准准确率）
- `02 筛选与排序`：模式分段、Mod 多选标签（并集）、难度区间双滑块（范围随数据自动定界）、最低存活率、排序依据、一键重置
- `03 收益 × 难度`：手写 SVG 散点图（横轴定数、纵轴 PP/h、按 Mod 着色，悬停查看详情）
- `04 推荐谱面`：表格展示（存活率条、预计 PP、PP/h、时长），点击标题跳转 osu! 页面
- `05 这些数字怎么来的？`：可展开的方法口径与隐私说明

## 数据生成

`scripts/build_dataset.py` 只使用 osu! API v2 的 **client credentials（公开端点）** 与 Python 标准库，不接触个人 OAuth 凭据或成绩库：

```bash
export OSU_CLIENT_ID=...
export OSU_CLIENT_SECRET=...
python scripts/build_dataset.py --limit 50     # 约 4 分钟；当前 data/recommend.json 即 50 张谱面 = 200 条
```

- `--limit` 是谱面数（每张产出 NM/HD/HR/DT 4 条）；`--limit 200` 约 15 分钟
- 凭据也可用 `--client-id` / `--client-secret` 传入；根目录 `config.example.json` 只是字段模板，脚本不会自动读取它
- 当前 `data/recommend.json`（2026-12-28 生成）：50 张 ranked taiko 谱面 × 4 Mod = 200 条，社区整体通过率 26.0%

### 公开统计口径

- **谱面池**：`/beatmapsets/search` 中的 ranked osu!taiko 谱面，按 `--sort`（默认 `plays_desc`，保证社区样本量）分页获取。
- **Modded 星数**：对每张谱面的 NM / HD / HR / DT 分别调用 `POST /beatmaps/{id}/attributes`，使用真实的 `star_rating`、`max_combo` 与 `mono_stamina_factor`。
- **存活率 `passRate`**：来自谱面公开统计 `passcount / playcount` 的社区聚合通过率，按全池通过率做小样本平滑（`--prior-plays` 默认 50）。公开 API 不提供分 Mod 通过次数，因此这是全 Mod 综合值；`--min-plays`（默认 50）以下的谱面不纳入。
- **预计 PP `netPP`**：移植 osu!lazer 开源的 `TaikoPerformanceCalculator`（难度版本 20260706）公式，按「全连 + 基准准确率（`--reference-accuracy`，默认 0.97）」与公开 Modded 属性估算单次游玩 PP。公开 attributes 接口返回 `mono_stamina_factor`（已采用），但不返回 `rhythm_difficulty` / `consistency_factor`，因此不做节奏惩罚、`consistency_factor` 取 1.0，结果是**可解释的公开口径估算**，不等于任何玩家的实际得分。
- **PP/h `ppPerHour`**：`netPP ÷ 预计游玩时长（小时）`，DT 按 1.5 倍速缩短时长。
- 接口限速约 60 次/分钟，脚本默认每次请求间隔 1.05 秒（`--pace` 可调）；`--limit 200` 约需 15 分钟（每张谱面 4 次 attributes 请求）。

输出字段：`generatedAt`、`notice`、`items[]`（`id/title/star/mods/lengthSec/gameMode/passRate/netPP/ppPerHour/note/url`），其中 `netPP` 表示「预计单次 PP」（为兼容前端保留字段名）。任何个人 OAuth 凭据或成绩数据库都**不得**进入本公开仓库。

## 测试与校验

```bash
python -m unittest discover -s tests -v   # 16 项标准库单测
python scripts/validate_dataset.py         # 单独校验 data/recommend.json
```

- `tests/test_build_dataset.py` 不依赖第三方库：覆盖 `taiko_pp`（单调性、HD 加成、无效输入）、`smoothed_pass_rate`（平滑与边界）、`beatmap_title`、`estimate` 字段与 `ppPerHour` 派生公式、`search_ranked_taiko` / `fetch_beatmaps` / `fetch_attributes`（mock HTTP 分页与参数）、数据校验器对坏数据的检测、页面只引用本地静态资产
- `scripts/validate_dataset.py` 校验 `data/recommend.json`：必填字段、取值范围、`ppPerHour` 与 `netPP`/时长自洽、URL 格式、重复 `(id, mods)`；可直接用于本地或 CI
- `.github/workflows/pages.yml` 在部署前执行这组测试与校验，坏数据不会上线

## 隐私与许可

- 本站不收集访客数据，不请求任何 osu! 用户授权
- 本项目代码采用 MIT 许可；与 AlphaOSU 上游仓库无代码复用关系
