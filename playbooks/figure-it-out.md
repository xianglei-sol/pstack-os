# Playbook: 探索与兜底（Figure It Out）

> 核心原则：对齐最小“苹果派”验收，先跑通最小可验证切片，不因模糊而空转。

## 适用场景

未命中 `bug` / `feature` / `refactor` / `perf` / `investigation` / `incident` / `orchestrate` / `shipping` 明确意图的开放式或新颖任务。

## 执行步骤

1. **快速对齐（3–5 句）**
   - 复述：目标、约束、最小可验收结果（苹果派）。
   - 若存在高风险或实质歧义（不可逆写入/权限/资金），一次只问一个关键问题澄清；低风险可逆场景直接推进（`principle-never-block`）。
2. **切最小切片**（`principle-sequence-units`）
   - 把开放目标拆成 1 个今天就能拿到真实反馈的最小闭环切片。
3. **按需切换专用 Playbook**
   - 一旦摸清任务实质（例如其实是性能瓶颈或线上数据口径问题），立即切换至对应 playbook 执行。
4. **验证与沉淀**（`principle-prove-it-works`）
   - 用真实命令/输出验证切片结果；若形成可复用路径，建议通过 `reflect` 沉淀或补充路由规则。

## 完成标准（Proof of Work）

- 目标与约束对齐说明
- 已交付的最小切片及其真实运行证据
- 明确的下一步选项（如需继续推进）
