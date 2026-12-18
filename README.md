# astrbot_plugin_group_welcome

AstrBot 插件：群入群验证与欢迎语。用中文交流。

三插件拆分（群管 / 入群流程 / 关键词回复）里的入群流程插件，方案见原仓库
`astrbot_plugin_w1ndys_rules` 的 `specs/split-into-three-plugins/`。

## 当前状态

本仓库已可安装，当前已完成并验收 W1：QQ 官方 WebSocket 群的数学题按钮验证闭环。

- 配置 `verify_groups` 和 `welcome_groups` 时填写规范群会话 ID，例如 `qq_official_test:GroupMessage:GROUP_OPENID`；插件会从事件原始群 ID 重新构造该 ID，不要求关闭 AstrBot 的 `unique_session`。
- 入群后发送带三个回调按钮的 Markdown 加减题，发送成功后按 `verify_mute_seconds` 禁言。
- 只有题目对应的成员答对才解禁并关闭 pending，随后按欢迎配置发送群内欢迎语；错误点击、其他成员和旧题点击均静默忽略。
- 提醒、自动移出、OneBot、管理页、本群欢迎语覆盖和群名映射尚未实现。

QQ 官方宿主必须已经支持群成员加入/退出 WebSocket 事件，并允许插件使用 QQ 官方消息和群成员管理接口。当前宿主补丁见 PR #12014；仅查看 AstrBot 版本号不能证明已包含该补丁。

## 依赖

无额外第三方包，`requirements.txt` 保持空文件；运行时只依赖 AstrBot 宿主，不依赖另外两个插件。

## 编码契约

本仓库开发默认启用 `.agents/skills/human-coding-contract/SKILL.md`（人话编码契约 / 土法编码 / 分层交付），规则见 `AGENTS.md`。

## 检查

```bash
# 两条都在仓库根执行；括号让 unittest 跑完回到根目录，保证 ruff 作用于全仓
(cd tests && ../.venv/bin/python -m unittest)
ruff check .
```

`.venv` 按需在本机自建，不入库。`ruff check .` 必须在仓库根跑，不要在 `tests/` 下跑，否则只检查测试目录。
