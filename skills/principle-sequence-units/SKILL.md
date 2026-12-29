---
name: principle-sequence-units
description: "将大任务拆分为窄作用域、可独立验证的原子步骤与受控提交单元。"
---

# principle-sequence-units

小步快跑且每一步可回滚，胜过一次性巨型改动。

## 规则

- 每个工作单元只解决一个清晰子目标，并拥有明确的 `owner_paths` 文件边界（并发时零重叠）。
- 每完成一个单元就跑一次定向验证；未通过前不堆积下一层变更。
- 跨模块改动优先按“契约/数据结构 → 核心实现 → 测试/evals → 文档同步”顺序推进。
- 多人/多 Agent 并行任务走 [orchestrate.md](../../playbooks/orchestrate.md)。
