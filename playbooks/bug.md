# Playbook: Bug 修复

> 核心原则：先复现、再定位、最小补丁、真实校验、失败即反思。

## 适用场景

报错、异常、断言失败、逻辑回归、口径偏差或可复现缺陷。

## 执行步骤

1. **复现现场**（`principle-fix-root-causes`）
   - 先用最小命令或失败单测稳定复现；无法复现时明确标注条件缺失，不盲改代码。
2. **定位根因**
   - 追踪真实调用链与输入数据，写下明确假设。
   - **同假设连续失败 2 次即停**：回退到证据层重新查证，禁止叠补丁掩盖症状。
3. **最小修复**（`principle-laziness-protocol`）
   - 只改根因所在处，不顺手重构无关代码；复杂逻辑补简洁中文注释（Why）。
4. **行为验证**（`principle-test-behavior` + `principle-prove-it-works`）
   - 新增或更新覆盖回归路径的测试，测公开行为而非内部 mock；禁止删断言或放宽阈值。
   - 运行真实测试命令与 `audit` / `diff-hygiene`，贴出输出摘要。
5. **反思沉淀**（`reflect`）
   - 若修复过程中走弯路、踩坑或属于同类复发问题，执行：
     `python runtime/pstack_cli.py rsi reflect --title "<标题>" --symptom "<现象>" --lesson "<根因与教训>" --category "<hook|unit-test|eval|script-guard>" --pattern-key "<key>"`

## 完成标准（Proof of Work）

- 复现证据（修复前失败 / 修复后通过）
- 最小 diff 说明与未改动范围
- 测试与门禁命令真实输出（Exit 0）
