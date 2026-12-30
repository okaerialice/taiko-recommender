# 贡献指南

[English](CONTRIBUTING.md)

感谢愿意帮忙改进这个项目。它是个人维护的小型开源项目，范围有意保持克制，提交前请先看下面的约定。

## 可以提什么

- 数据或计算口径的错误（谱面筛选、PP 估算、存活率平滑、个人页舒适点等）
- 前端交互 / 可访问性 / 中英文文案问题
- 便携版打包、自动重建工作流、部署脚本（`serve.py`）的缺陷
- 文档与实现不一致之处
- 小范围、目标明确的功能建议（先开 Issue 讨论，再动手）

## 开发与测试

只需要 Python 3.9+ 标准库，**不需要 `pip install`**：

```bash
python -m unittest discover -s tests          # 全部单测
python serve.py --no-open                     # 本地预览（默认 http://127.0.0.1:8000）
python scripts/build_dataset.py --help        # 数据集生成（需 osu! API 凭据）
```

- 改动尽量小而聚焦，一个 PR 解决一件事
- 修改 `serve.py` / 前端逻辑 / 打包配置时请同步补或改 `tests/` 下的测试，并确保全部通过
- 改动涉及页面文案时，请同时更新中英文（`README.md` / `README.zh.md`、`personal.js` / `app.js` 里的字典）
- 改动测试数量或候选池统计时，顺手更新 README 里写死的数字

## 绝对不要提交

- 任何真实凭据：`config.json`、`data/secret.json`、`auth.json`、osu! OAuth 的 client secret、GitHub Token
- 个人成绩数据库或任何未公开的玩家数据
- `serve.py` 的静态文件白名单之外的运行产物（日志、构建目录等）

安全相关问题请不要开公开 Issue，按 [SECURITY.zh.md](SECURITY.zh.md) 私下报告。

## 提交 PR

1. Fork 并基于 `main` 开分支
2. 填好 PR 模板里的检查项
3. 在 PR 描述里说明：改了什么、为什么、怎么验证的
4. 维护者可能会要求拆分或缩减范围；未合并前请保留原分支

## 许可

提交贡献即表示你同意以 [MIT License](LICENSE) 发布你的改动。
