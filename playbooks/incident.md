# Playbook: 线上故障与指标排查

> 核心原则：先查新鲜度，再分层取证，严禁无证据归因；未验证即停。

## 适用场景

线上核心服务/订单处理成功率下降、回调突刺、引擎或供应商差距异常、监控告警或线上报错排查。

## 执行步骤

1. **证据新鲜度核验**（必备前置）
   - 运行 `python runtime/pstack_cli.py bridge run freshness`（或 `--dry-run` 预检），确认本地代码是否落后线上版本。
   - 牢记四不等于（详见 [domain-invariants](../brain/principles/domain-invariants.md)）：本地 ≠ 线上、缓存 ≠ 当前、采样未命中 ≠ 未发生、静态检查 ≠ 行为通过。
2. **分层只读取证**（`domain-ops-bridge`）
   - **指标层**：用 `report` / `verify-指标口径` 确认波动区间、量级与场景（指标口径 必合并 `ios + intelligent_ios`，周期率按加权计算）。
   - **日志/事件层**：用 `es` / `logs` 按 `traceId`（BJS 开头）精确下钻；`requestId`（HT 开头）仅用于业务中台对账。
   - **配置层**：用 `config` 核对当前线上开关与阈值，不依赖旧缓存。
   - 大输出自动由 `output_guard` 落盘，防止上下文溢出（`principle-guard-context`）。
3. **收敛与止损判断**
   - 区分事实与推断；同假设失败 2 次即停并重查证据。
   - 若证据断链或权限受阻，**立即停在未验证处并报告缺口**，禁止猜根因。
   - 涉及线上止血/回滚/配置修改时，走 **Strict** 档人工确认并附观测指标。
4. **复盘与 RSI 沉淀**（`reflect`）
   - 故障定位完成后，参照 [TEMPLATE.md](../brain/incidents/TEMPLATE.md) 记录复盘；若属可预防问题，执行 `rsi reflect` 并推动晋升至单测/eval/script-guard。

## 完成标准（Proof of Work）

- 时间窗、影响面与口径核对声明
- 分层证据摘要（命令 + 关键输出 + 落盘路径）
- 已证实根因 vs 未验证推断
- 止损/回滚建议与观测指标（Strict）
