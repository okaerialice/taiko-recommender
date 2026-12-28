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
- 难度区间、最低存活率、排序依据（PP/h、净 PP 增益、存活率、定数）
- 概览指标 + 推荐列表，点击谱面跳转 osu! 页面
- 「数据说明」弹窗解释指标口径

## 数据生成

`scripts/build_dataset.py` 使用 osu! API v2 的 **client credentials（公开端点）** 拉取 ranked taiko 谱面：

```bash
export OSU_CLIENT_ID=...
export OSU_CLIENT_SECRET=...
python scripts/build_dataset.py --limit 200
```

当前 `estimate()` 是公开数据的占位估算公式，输出**非个性化**推荐。要做真正可信的公开统计，需要替换为社区聚合成绩口径；任何个人 OAuth 凭据或成绩数据库都**不得**进入本公开仓库。

## 隐私与许可

- 本站不收集访客数据，不请求任何 osu! 用户授权
- 本项目代码采用 MIT 许可；与 AlphaOSU 上游仓库无代码复用关系
