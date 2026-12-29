---
date: 2026-12-29
type: pattern
status: active
---

# 已验证工程模式

以下模式均经过本地测试、评估或实盘排障验证，可直接复用。

## 1. 大输出自动落盘（`output_guard`）

- 工具调用输出超过 `20KB` 或 `200` 行时，通过 `$PSTACK_OS_HOME/lib/output_guard.py` 自动落盘临时文件并只向模型返回紧凑摘要，避免撑爆上下文窗口。

## 2. Windows PowerShell 5.1 兼容性

- `.ps1` 脚本必须以 **UTF-8 with BOM** 保存，避免中文字符串或参数解析乱码。
- 禁止使用 `&&`、`||`、`?:` 等 PowerShell 7+/Bash 语法；逗号分隔多目标建议手动 `split(",")` 校验。

## 3. POSIX Shell 脚本兼容性（macOS / Linux）

- `.sh` 脚本必须使用 **LF (`\n`)** 换行且不带 BOM，避免 `#!/usr/bin/env sh` 报错。

## 4. Windows 临时 Git 目录清理防护

- 在 Windows 上调用 `git` 子进程后，临时目录可能触发短暂文件句柄占用（`WinError 32`）。
- 单元测试一律使用 `tempfile.TemporaryDirectory(ignore_cleanup_errors=True)`。

## 5. 中文业务注释 + 结构化排查日志

- 复杂业务口径、并发/锁/幂等/重试/兜底逻辑写简洁中文注释，重点说明 **Why**。
- 关键状态流转统一输出 `[节点名] key=value`（如 `traceId=... code=... reason=...`），禁止拼接明文凭据。

## 6. Windows 路径正则替换防转义

- 使用 `re.sub` 替换含反斜杠的 Windows 路径时，使用 `lambda _m: replacement` 而非裸替换字符串，避免 `\t`、`\n` 等被误解析为转义序列。
