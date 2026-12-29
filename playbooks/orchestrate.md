# Playbook: Noodle 多 Agent 编排（Kitchen Brigade）

> 核心原则：文件所有权严格隔离、worktree 并行派发、真实验证、按 Trust Mode 门禁合并。

## 适用场景

跨多模块大改造、多阶段迁移、并行独立任务或 `ruminate` 产出的 `rsi-promote` 批量治理。

## 执行步骤

1. **备料与检视（Mise en place）**
   - 运行 `python runtime/pstack_cli.py noodle mise` 刷新可用 skills/playbooks/trustMode 与当前活跃订单。
2. **登记 Backlog（去重）**
   - `python runtime/pstack_cli.py noodle backlog-add --title "<任务>" --skill "<skill>" --owner-paths "<p1,p2>" --risk "<fast|standard|strict>" --dedupe-key "<key>"`
3. **排程与 `owner_paths` 隔离**
   - 运行 `noodle schedule` 生成 Order；**重叠的 `owner_paths` 自动阻断并发**，防止互相覆盖。
   - 严格遵循 `principle-sequence-units` 与 `principle-guard-context`：每个 worker 只读/改自己负责的切片。
4. **Worktree 隔离派发**
   - `noodle dispatch --order-id <id> --use-worktree`（预演可加 `--dry-run`），在独立分支/工作树执行，不污染主工作区。
5. **真实验证与自动反思**
   - `noodle verify --order-id <id> --cmd "<验证命令>"`。
   - 校验通过 → `verified`；失败 → `rejected` 并自动触发 `rsi reflect` 记录 `order-verify-<skill>` 模式。
6. **Trust Mode 合并门禁**
   - `noodle merge --order-id <id> [--approved-by <name>]`：
     - `manual`：一律阻断；
     - `supervised`：必须提供 `approved_by`；
     - `auto`：仅放行 `verified` 且非 `strict` 订单。

## 完成标准（Proof of Work）

- `mise` 与各 Order 状态表（含 `owner_paths` 与 `risk_tier`）
- 每个 Order 的 `verify` 命令退出码与 Proof of Work
- `merge` 结果（含审批人或阻断原因）
