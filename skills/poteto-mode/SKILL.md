---
name: poteto-mode
description: "pstack-os 单一入口总控路由：将任务确定性映射至 9 套 playbooks、核心 principle 与 Proof of Work 门禁。"
---

# poteto-mode

所有非平凡任务的统一前门（Single Front Door）。

## 工作流

1. 执行路由：
   `python runtime/pstack_cli.py route --task "<任务描述>"`
2. 根据返回的 `playbook` 加载对应流程（见 [playbooks/INDEX.md](../../playbooks/INDEX.md)）。
3. 同步遵循返回的核心 `principle-*` 与实用技能（如 `how`、`why`、`architect`、`interrogate`、`unslop`）。
4. 判定风险档位：`Fast`（最小 diff + 定向验证）、`Standard`（契约 + 测试）、`Strict`（设计对齐 + 回滚方案 + 上线观测指标 + 人工审批）。
5. 结束前输出 **Proof of Work**：实际命令、退出码、关键输出摘要与未验证项；遇到失败或纠错自动触发 [reflect](../reflect/SKILL.md)。
