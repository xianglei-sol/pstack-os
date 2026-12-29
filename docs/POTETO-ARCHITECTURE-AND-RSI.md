# pstack-os 架构深潜：三支柱与 RSI 递归自进化闭环

本文解释 [pstack-os](../README.md) 如何将 Lauren Tan（`@poteto` / 土豆姐）的工程实践落地为可审计、可回滚的本地 AI OS 旁路系统。核心原则只有一条：**靠确定性结构锁死规则，不靠越写越长的 Prompt 祈祷模型记住。**

## 1. 倒金字塔："All Code Is Slop" 工程命题

传统 AI 协作的通病是“出错 → 往 `AGENTS.md` 加一段提醒 → 上下文膨胀 → 模型注意力分散 → 再次出错”。土豆姐的 **倒金字塔（Inverse Pyramid）** 把约束按可靠性从高到低分层：

```mermaid
flowchart TD
    L1["顶层（最薄，变化最快）：Prompt / AGENTS.md 宪章<br/>只放路由、红线、索引（<= 4096B）"]
    L2["中层：按需 Skill / Playbook / brain/ 语义<br/>平时不占主上下文，命中意图再加载"]
    L3["底座（最厚，最可靠）：确定性代码约束<br/>hook / unit-test / eval / script-guard / gatekeeper"]
    L1 --> L2 --> L3
```

**推论**：
- 任何需要“下次别再犯”的教训，最终归宿不是更长的 Markdown，而是 [evals/corrections.jsonl](../evals/corrections.jsonl) 中的 `promoted=true` 且落地到 `hook` / `unit-test` / `eval` / `script-guard`。
- [AGENTS.md](../AGENTS.md) 与 [CLAUDE.md](../CLAUDE.md) 保持字节级同步并硬限 ≤ 4096B，所有 `skills/*/SKILL.md` 的 YAML frontmatter 总量硬限 ≤ 12000B。超预算直接让 [gatekeeper 审计](../runtime/pstack_cli.py) 失败。

## 2. 三支柱拆解

### 2.1 `pstack`：单入口路由与微技能矩阵

- **单入口 `/poteto-mode`**：开发者不需要记忆 20 个指令名称，通过 `pstack_cli.py route --task "<描述>"` 或 `/poteto-mode` 将任意任务映射到 [playbooks/INDEX.md](../playbooks/INDEX.md) 中的 9 套确定性剧本：
  - `incident` / `bug` / `feature` / `refactor` / `perf` / `investigation` / `orchestrate` / `shipping` / 兜底 `figure-it-out`。
- **8 个 `principle-*` 微技能**：将“实证交付（prove-it-works）”“先复现再修根因（fix-root-causes）”“先删后加（laziness-protocol）”“上下文隔离（guard-context）”“可逆操作不阻塞（never-block）”“原子分片（sequence-units）”“测行为不测实现（test-behavior）”“结构化固化（encode-in-structure）”拆为独立小文件，按任务动态组合。
- **6 个工程工具技能**：`how`（只读梳理链路）、`why`（追查设计意图）、`architect`（动手前对齐边界）、`interrogate`（对抗式评审）、`arena`（多方案并行比稿）、`unslop`（剔除废话与冗余代码）。
- **`benny` 自动化包映射**：在 `pstack-os` 中体现为 4 个携带 `schedule:` frontmatter 的周期技能（`reflect` / `ruminate` / `meditate` / `domain-ops-bridge`），由 `noodle_engine.discover_scheduled_skills` 自动发现并写入 `.noodle/mise.json`，无需手工维护定时清单。

### 2.2 `brainmaxxing`：持久化记忆与知识新陈代谢

`brain/` 采用 Obsidian 兼容格式（YAML frontmatter + `[[wikilink]]`），并由 **三阶段维护动词** 保持零死链、零孤儿：

1. **`reflect`（反思写入）**：每次会话结束或验证失败时，落盘 `brain/sessions/YYYY-MM-DD-<slug>.md`，追加记录到 [evals/corrections.jsonl](../evals/corrections.jsonl)，并幂等更新 [brain/index.md](../brain/index.md) 的 `AUTO-SESSIONS` 锚点块。
2. **`ruminate`（反刍挖矿）**：扫描 `corrections.jsonl` 中同 `pattern_key` 重复 ≥ 2 次且尚未 `promoted` 的模式，同时扫可选会话日志（`[FAIL]` / `ERROR` / `/correct` / `再次`）与 Git 提交（`fix` / `revert` / `hotfix`）；启用 `write_backlog=True` 时，按 `dedupe_key=rsi-promote:<pattern_key>` 幂等写入 `.noodle/backlog.json`。
3. **`meditate`（冥想修剪）**：检出孤儿笔记、失效 `[[wikilink]]`、以及 `status: stale` 或超期 `draft` 笔记；启用 `apply_prune=True` 时迁移至 `brain/.archive/` 并刷新索引，防止过期经验污染上下文。
4. **`promote`（结构晋升）**：强制要求目标类目属于 `{"hook", "unit-test", "eval", "script-guard"}`，拒绝纯文档类目（`prose` / `brain-pattern`），同时将关联的 `.noodle/backlog.json` 工单标为 `done`。

### 2.3 `noodle`：厨房编排系统（Kitchen Brigade）

Noodle 用餐饮后厨分工模型管理多任务并发与安全交付：

| 厨房概念 | pstack-os 落地 | 关键约束 |
|---|---|---|
| Mise en place（备菜） | `.noodle/mise.json` | 汇总 `trustMode`、`scheduledSkills`、backlog 摘要、活跃工单与 RSI 计分卡 |
| Backlog（点单池） | `.noodle/backlog.json` | 按 `dedupe_key` 去重，携带 `owner_paths`、`risk_tier`、`verify_cmd` |
| Orders（出餐单） | `.noodle/orders.json` | 调度器校验 `owner_paths` 不与活跃工单或同批工单重叠，防并发踩踏 |
| Station（独立工位） | `.noodle/worktrees/<order_id>` | 当目标 Git 仓 ≥ 1 提交且 `use_worktree=True` 时创建隔离 worktree |
| Pass Check（出菜检验） | `verify_order` | 运行真实 `verify_cmd` 写入 Proof of Work；失败自动标 `rejected` 并触发 `rsi_engine.reflect` |
| Expediter Gate（放行门禁） | `merge_order` | `manual` 恒阻断；`supervised` 需非空 `approved_by`；`auto` 放行已验证的非 `strict` 工单 |

## 3. RSI 递归自进化闭环

```mermaid
flowchart TD
    A["任务执行 / 工单 verify 失败"] --> B["reflect: 写 brain/sessions + corrections.jsonl + brain/index.md"]
    B --> C["ruminate: 聚合 unpromoted_repeats + transcript + git fix 簇"]
    C -->|"同 pattern_key >= 2 次未晋升"| D["幂等写入 .noodle/backlog.json (rsi-promote:key)"]
    D --> E["Noodle 调度 -> worktree 修复 -> 写 hook/unit-test/eval/script-guard"]
    E --> F["verify_order 真实命令通过 (Proof of Work)"]
    F --> G["promote: 标记 promoted=true + backlog done"]
    G --> H["gatekeeper + run_evals 锁定回归"]
    H --> I["meditate: 清理孤儿/过期笔记到 brain/.archive/"]
    I --> J["scorecard: code_enforced_rate_pct 提升"]
```

## 4. 旧版 `D:\pstack-os` 与 `pstack-os/` 对比

| 维度 | 收编前（双层 Sidecar） | 当前统一单仓（`$PSTACK_OS_HOME`） |
|---|---|---|
| 接入方式 | 规则/脚本分散且存在旁路嵌套 | 单一干净跨平台仓库，依赖 `$PSTACK_OS_HOME`，22 个技能统一管理 |
| 任务入口 | 需人工挑选具体 Skill | 单入口 `/poteto-mode` + `pstack_cli.py route` 确定性路由 9 套剧本 |
| 规则预算 | 依赖人工克制文档膨胀 | `gatekeeper` 硬卡 `AGENTS.md ≤ 4096B`、Skill frontmatter 总量 ≤ 12000B |
| 经验沉淀 | `record_correction.py` 单向记录 | `reflect -> ruminate -> backlog -> verify -> promote -> meditate` 全闭环 |
| 多任务编排 | 无统一工单/路径锁机制 | Noodle `owner_paths` 互斥调度 + worktree 隔离 + 信任门禁 |
| 失败反馈 | 人工发现后补记录 | `verify_order` 失败自动写 Proof of Work 并触发 `reflect` |
| 评估回归 | [evals/scenarios.json](../evals/scenarios.json) 旧集 | 独立 15 场景 [run_evals.py](../evals/run_evals.py) + 4 套 `unittest` |
| 宿主切换 | `sync-hosts.ps1` 单版同步 | [switch-host.ps1](../scripts/switch-host.ps1) 单仓一键同步多宿主 |

## 5. 相关文档

- 上手操作与小白指南见 [BEGINNER-GUIDE.md](BEGINNER-GUIDE.md)；专业 CLI 对照见 [PRODUCTION-USAGE-GUIDE.md](PRODUCTION-USAGE-GUIDE.md)。
- 配置阈值与默认 `trustMode` 见 [pstack.config.json](../pstack.config.json)。
