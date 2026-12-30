# 安全策略

[English](SECURITY.md)

## 支持的版本

| 版本 | 是否接收安全修复 |
| --- | --- |
| `main` 分支 | ✅ |
| 最新 Release（当前 `v0.4.x`） | ✅ |
| 更早版本 | ❌ 建议先升级 |

## 报告漏洞

请**不要**在公开 Issue、PR 或讨论里披露未修复的安全问题。请使用 GitHub 的私密漏洞报告：

<https://github.com/okaerialice/taiko-recommender/security/advisories/new>

反馈时请尽量包含：受影响的版本或提交、复现步骤、影响范围（能否读取凭据 / 绕过限流 / 让 Pages 或便携版暴露不该公开的文件等），以及可能的修复方向。

这是个人维护项目，回复尽力而为；修复发布后会在 Release 说明里致谢（如你愿意）。

## 范围与说明

- **凭据**：本项目只通过环境变量或本地 `--secret config.json` 读取 osu! OAuth 凭据；任何页面、JS、静态资源、Pages 产物都不应包含凭据。若发现凭据泄露到仓库或线上产物中，请按上面的方式私密报告。
- **`sharecode` 不是秘密**：`api-config.js` 里的 `TAIKO_PUBLIC_SHARECODE` 是有意公开的访问凭证，方便任何人免注册查询；发现它不算漏洞。
- **静态文件白名单**：`serve.py` 只允许访问 `ALLOWED_STATIC` 里的 8 个文件，其余（`config.json`、源码、`.git`、日志等）必须返回 404。绕过白名单属于有效报告。
- **限流**：`TAIKO_PUBLIC=1` 时按 `X-Forwarded-For` 每 IP 限流并限制并发。可直接绕过限流或并发上限的情况属于有效报告。
- **在线服务的 `?sharecode=` 网关**由外层托管环境提供，不在 `serve.py` 内；自托管部署请自行在反向代理层加访问控制（见 [DEPLOY.zh.md](DEPLOY.zh.md)）。
- **前端与数据**：XSS、注入、恶意数据集内容导致页面执行脚本，或页面加载外部资源泄露访客信息，均属于有效报告。

## 不要发送

- 你自己的或他人的真实 osu! 凭据、密码、Token、个人成绩数据库
- 对他人的真实攻击行为或大规模扫描
