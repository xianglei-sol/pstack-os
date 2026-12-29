---
date: 2026-12-29
type: decision
status: active
---

# ADR 0001：统一单仓与跨平台 `PSTACK_OS_HOME` 架构决策

## 背景

`pstack-os` 将 Lauren Tan（`@poteto`）三支柱工程体系（`pstack` + `brainmaxxing` RSI + `noodle`）落地为本地可审计、可回滚的 Personal AI OS，需要同时支持 Windows、macOS 和 Linux 并保持零第三方 Python 依赖。

## 决策

1. **单一干净仓库**：将宪章、技能、剧本、记忆库、运行时、Hook、评估与测试统一收敛在单仓根目录，消除多层嵌套与重复规则文件。
2. **环境变量去硬编码**：全部路径解析优先读取 `$PSTACK_OS_HOME`（未设置时自动回退当前检出目录），避免绑定特定盘符或用户名。
3. **跨平台薄封装**：运维脚本核心逻辑收敛在纯 stdlib Python（`scripts/switch_host.py`、`scripts/install_pstack_hooks.py`），Windows 使用 UTF-8 BOM `.ps1`、macOS/Linux 使用严格 LF `.sh`。
4. **安全与预算门禁**：由 `runtime/gatekeeper.py` 守住 `AGENTS.md == CLAUDE.md <= 4096B`、Skill frontmatter ≤ 12000B、0 断链、0 孤儿笔记与 0 凭据泄漏。

## 后果

- 优点：开箱即用、`git clone` 到任意目录即可运行、跨平台一致且易于团队分发。
- 保障：每次改动通过 `python runtime/pstack_cli.py audit`、`unittest` 与 `evals/run_evals.py` 实证门禁。
