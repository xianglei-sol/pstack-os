---
date: 2026-12-29
type: pattern
status: active
---

# 已验证工程模式

经 Windows + Python + PowerShell 5.1 实战验证的可复用工程模式。

## 1. 大输出落盘（`output_guard`）

- 当外部脚本或命令输出超过 `20KB` 或 `200` 行时，自动溢出写入临时文件并仅向上下文返回摘要与文件路径，防止上下文爆炸。
- `runtime/business_bridge.py` 统一复用 `/lib\output_guard.py`。

## 2. PowerShell 5.1 与 UTF-8 BOM

- 所有 `.ps1` 脚本必须以 **UTF-8 WITH BOM**（`EF BB BF`）保存，避免 Windows PowerShell 5.1 解析中文字符串乱码或报错。
- 禁止使用 `&&`、`||`、`?:` 等 PS7+ 语法；用 `;` 并检查 `$LASTEXITCODE` 或 `$?`。
- 通过 `-File` 传参时避免依赖脆弱的数组绑定，优先传入逗号分隔字符串并在脚本内手工拆分。

## 3. Windows Git 临时目录清理（WinError 32）

- Python 单元测试在临时目录调用 `git` 时，`.git/objects` 只读文件或句柄残留常触发 `PermissionError / WinError 32`。
- 统一使用 `tempfile.TemporaryDirectory(ignore_cleanup_errors=True)`，避免收尾清理误伤测试结果。

## 4. 中文业务注释（Why）与结构化日志

- 复杂业务口径、幂等/锁/重试/兜底、平台兼容约束写简洁中文注释，说明“为什么这样做”。
- 关键路径日志统一采用 `[节点名] key=value` 格式（如 `[dispatch] order_id=... worktree=... code=...`），禁止打印明文凭据。

## 5. Windows 路径与 `re.sub` 替换

- 在 Python `re.sub(pattern, repl, text)` 中，若 `repl` 含 Windows 反斜杠路径（如 `/...`），必须传入 lambda（`lambda _m: repl`），避免 `\t`、`\n` 或 `\1` 被解释为正则转义。
