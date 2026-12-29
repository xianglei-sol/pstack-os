# Playbook: 交付与收口（Shipping）

> 核心原则：去噪、过门禁、附证据卡、Strict 必带回滚与观测。

## 适用场景

代码变更收尾、PR 提交前检查、阶段性合并或上线准备。

## 执行步骤

1. **去噪精简**（`unslop`）
   - 删掉多余 AI 腔解释、无用调试代码、重复注释与未授权改动。
2. **对抗自审**（`interrogate`）
   - 快速检查边界条件、异常处理、幂等性、并发安全与凭据泄漏风险。
3. **跑门禁与测试**（`principle-prove-it-works`）
   - 运行 `python runtime/pstack_cli.py audit`
   - 运行 `python runtime/pstack_cli.py hook pre-commit`（或 `bridge run diff-hygiene`）
   - 运行相关单测与 `evals/run_evals.py`
4. **文档联动核对**
   - 确认契约、口径、开关、CLI 参数变更已同步到对应 `SKILL.md`/playbook/brain；无影响则注明“文档无需更新”。
5. **输出 Proof of Work 交付卡**
   - 变更范围与最小 diff 摘要
   - 真实校验命令与 Exit Code
   - 风险档位：**Strict 档必附回滚方案与上线观测指标**
   - 未验证项 / 剩余风险说明

## 完成标准（Proof of Work）

- 全部门禁与测试 Exit 0（禁跳测/删断言）
- Proof of Work 卡片完整无遗漏
- 无未提交临时文件或敏感信息
