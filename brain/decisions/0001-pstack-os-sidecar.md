---
date: 2026-12-29
type: decision
status: active
---

# ADR 0001：统一单仓与跨平台 `PSTACK_OS_HOME` 架构决策

## 背景

`pstack-os` 将三支柱工程体系（`pstack` + `brainmaxxing` RSI + `noodle`）整合为一个轻量、零第三方依赖、跨平台（Windows / macOS / Linux）的 Personal AI OS 仓库。

## 决策

1. 以仓库根目录作为唯一 SSOT，通过环境变量 `PSTACK_OS_HOME` 解析路径，杜绝硬编码盘符或个人目录名。
2. 保留零第三方依赖的 Python 标准库核心：`lib/`（`secrets.py`、`output_guard.py`、`registry.py`）、`runtime/`（`rsi_engine`、`noodle_engine`、`gatekeeper`、`business_bridge`、`pstack_cli.py`）。
3. 宿主同步与 Git `pre-commit` 安装统一收口到跨平台脚本（`scripts/switch_host.py`、`scripts/install_pstack_hooks.py`），并附 `.ps1` 与 `.sh` 薄封装。
4. 通用工程不变量沉淀于 `brain/principles/domain-invariants.md`，企业私有扩展与凭据严格隔离在本地或私有层。

## 后果

- 优点：可克隆到任意目录与操作系统，单仓即可通过全量审计、单测与回归评估。
- 保障：由 `gatekeeper.py` 守住 `AGENTS.md == CLAUDE.md <= 4096B`、Skill frontmatter ≤ 12000B 与 0 断链/0 泄漏。
