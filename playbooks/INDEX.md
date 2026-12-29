# Playbooks 路由索引与 Trust Mode

> 本索引与 `python runtime/pstack_cli.py route --task "<任务>"` 确定性路由表一一对应。所有任务先经 [poteto-mode](../skills/poteto-mode/SKILL.md) 入口分流。

## 1. 任务路由表

| Playbook | 触发意图 / 关键词 | 默认加载 Skills | 风险基线 |
|---|---|---|---|
| [incident.md](incident.md) | 线上故障、成功率下降、告警、突刺、回调异常 | `domain-ops-bridge`, `principle-fix-root-causes`, `reflect` | Strict |
| [bug.md](bug.md) | bug、报错、异常、失败、回归缺陷 | `principle-fix-root-causes`, `principle-test-behavior`, `principle-laziness-protocol` | Standard |
| [feature.md](feature.md) | 新功能、实现、新增能力、扩展接口 | `architect`, `principle-sequence-units`, `principle-test-behavior` | Standard |
| [refactor.md](refactor.md) | 重构、拆分、清理冗余、去重 | `principle-laziness-protocol`, `principle-test-behavior`, `unslop` | Standard |
| [perf.md](perf.md) | 慢、耗时、延迟、性能、内存、吞吐 | `principle-prove-it-works`, `principle-fix-root-causes`, `principle-laziness-protocol` | Standard |
| [investigation.md](investigation.md) | 为什么、怎么工作、调研、只读分析、调用链 | `how`, `why`, `principle-guard-context` | Fast（只读） |
| [orchestrate.md](orchestrate.md) | 多阶段、编排、并行派发、大改造、批量迁移 | `architect`, `principle-sequence-units`, `principle-guard-context` | Standard/Strict |
| [shipping.md](shipping.md) | 交付、合并、PR、上线、发布前检查 | `unslop`, `interrogate`, `principle-prove-it-works` | Standard/Strict |
| [figure-it-out.md](figure-it-out.md) | 未匹配上述明确意图的探索性任务（兜底） | `principle-never-block`, `principle-sequence-units`, `principle-prove-it-works` | Fast/Standard |

## 2. Noodle Trust Mode 演进阶梯（L1–L4）

| 等级 | `trustMode` 配置 | 合并与放行规则 | 适用阶段 |
|---|---|---|---|
| **L1** | `manual` | 所有 Order 即使校验通过也阻断自动合并，仅产出建议与证据 | 新项目试运行、Strict 变更 |
| **L2** | `supervised`（默认） | 验证通过后需显式 `approved_by` 人工确认才可合并 | 日常生产研发 |
| **L3** | `auto`（非 Strict） | `status == "verified"` 且 `risk_tier != "strict"` 自动放行；Strict 仍需人工 | 高覆盖测试、稳态模块 |
| **L4** | `auto` + 闭环进化 | 在 L3 基础上由 `ruminate` 自动挖掘重复摩擦并入队 `rsi-promote` | RSI 成熟期 |

## 3. 关联文档

- 架构与 RSI 全景：[POTETO-ARCHITECTURE-AND-RSI.md](../docs/POTETO-ARCHITECTURE-AND-RSI.md)
- 日常使用手册：[PRODUCTION-USAGE-GUIDE.md](../docs/PRODUCTION-USAGE-GUIDE.md)
- 宪章：[AGENTS.md](../AGENTS.md)
