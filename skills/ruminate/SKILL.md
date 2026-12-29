---
name: ruminate
description: "挖掘纠错记录、会话日志与 git 历史中未晋升的重复摩擦，并入队 rsi-promote 任务。"
schedule: "daily or weekly after work sessions"
---

# ruminate

主动复盘历史信号，把“反复靠提醒兜底”的问题逼进代码门禁。

## 执行命令

```bash
python runtime/pstack_cli.py rsi ruminate --days 14 --write-backlog
```

可选传入 `--transcripts <path...>` 与 `--repo <path>` 以扫描会话失败信号与 `fix`/`revert`/`hotfix` 提交聚类。

## 产出

- 识别 `count >= 2` 且尚未晋升至代码层的 `unpromoted_repeats`。
- 自动去重并写入 `.noodle/backlog.json`（skill=`principle-encode-in-structure`，dedupe_key=`rsi-promote:<pattern_key>`）。
- 协同 `rsi scorecard` 跟踪代码固化率趋势。
