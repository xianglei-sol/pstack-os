# pstack-os

基于 Lauren Tan（`@poteto` / 土豆姐）三支柱工程体系（`pstack` + `brainmaxxing` RSI + `noodle`）构建的 **Personal AI OS**。支持 **Windows / macOS / Linux**，通过环境变量 **`PSTACK_OS_HOME`** 彻底消除硬编码路径——可克隆到任意盘、任意目录名（推荐仓库名 `pstack-os`）。

## 请先选择适合你的入口文档

| 你是谁 | 建议先看 |
|---|---|
| **第一次接触 / 不想背命令的小白** | [小白从零上手指南（BEGINNER-GUIDE.md）](docs/BEGINNER-GUIDE.md) — GitHub 克隆到日常使用，清楚标出「全自动 / 半自动 / 手动」 |
| **Antigravity 客户端配置与进阶** | [Antigravity 客户端指南（ANTIGRAVITY-CLIENT-GUIDE.md）](docs/ANTIGRAVITY-CLIENT-GUIDE.md) — 沙箱、模型、斜杠命令、`/swarm`、Hooks、MCP 与插件 |
| **熟悉 CLI 的研发工程师** | [专业技术手册（PRODUCTION-USAGE-GUIDE.md）](docs/PRODUCTION-USAGE-GUIDE.md) — 全量 CLI 参数、Noodle 队列、Trust Mode 与运维桥接速查 |
| **想了解底层设计哲学与 RSI 原理** | [架构与 RSI 深度拆解（POTETO-ARCHITECTURE-AND-RSI.md）](docs/POTETO-ARCHITECTURE-AND-RSI.md) — 倒金字塔、三支柱与 Mermaid 闭环图 |

## 三支柱总览

```mermaid
flowchart LR
    U["用户意图"] --> P["1. pstack 路由层<br/>/poteto-mode + 22 Skills + 9 Playbooks"]
    P --> N["2. Noodle 厨房编排<br/>mise -> backlog -> orders -> worktree -> verify -> merge"]
    N --> B["3. brainmaxxing 记忆与 RSI<br/>reflect -> ruminate -> meditate -> promote"]
    B -->|"结构化下沉为 hook / unit-test / eval / script-guard"| P
    B -->|"自动入队 rsi-promote 工单"| N
```

## 目录结构

| 路径 | 职责 |
|---|---|
| [AGENTS.md](AGENTS.md) / [CLAUDE.md](CLAUDE.md) | 字节级一致的极简宪章（预算 ≤ 4096B，基于 `$PSTACK_OS_HOME`） |
| [pstack.config.json](pstack.config.json) | 信任模式、预算上限、RSI 与并发配置 |
| [playbooks/INDEX.md](playbooks/INDEX.md) | 9 套任务剧本总索引与 L1–L4 信任梯度 |
| `skills/` | 22 个通用工程/RSI Skill（零重名） |
| [brain/index.md](brain/index.md) | Obsidian 兼容知识库索引与 `AUTO-SESSIONS` 锚点 |
| `registry/` & `lib/` | 无密服务注册表 + `secrets.py` / `output_guard.py` / `registry.py`（纯 stdlib） |
| `runtime/` | 核心引擎（`rsi_engine` / `noodle_engine` / `gatekeeper` / `business_bridge` / [pstack_cli.py](runtime/pstack_cli.py)） |
| `hooks/` & `.agents/` | Antigravity [agy_hook_adapter.py](hooks/agy_hook_adapter.py)（由 `switch_host.py` 按需生成全局 `hooks.json`）+ Git `pre-commit` 守卫 |
| `evals/` & `tests/` | [scenarios.json](evals/scenarios.json)（15 回归场景）+ 9 套单元/集成测试 |
| `scripts/` | 跨平台 [switch_host.py](scripts/switch_host.py)（附 `.ps1` / `.sh`）、[install_pstack_hooks.py](scripts/install_pstack_hooks.py)（附 `.ps1` / `.sh`）、`check_diff_hygiene.py`、`check_repo_freshness.py` |

## 快速开始（Windows / macOS / Linux）

**Windows (PowerShell)**：
```powershell
powershell -ExecutionPolicy Bypass -File scripts\switch-host.ps1 -Targets "antigravity-global" -Mode symlink -InstallAgyHooks -SetEnv -DryRun
python runtime\pstack_cli.py audit
python evals\run_evals.py
```

**macOS / Linux (bash / zsh)**：
```sh
export PSTACK_OS_HOME="$PWD"
sh scripts/switch-host.sh --targets antigravity-global --mode symlink --install-agy-hooks --dry-run
python3 runtime/pstack_cli.py audit
python3 evals/run_evals.py
```
