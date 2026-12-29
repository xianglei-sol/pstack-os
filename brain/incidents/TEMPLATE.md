---
date: 2026-12-29
type: template
status: active
---

# 故障与 RSI 复盘模板

复制本模板新建 `brain/incidents/YYYY-MM-DD-slug.md`，并在 `brain/index.md` 中添加对应的 wikilink。占位符请直接用纯文本或行内代码，不要写成虚假相对 Markdown 链接。

## 1. 基本信息

- **日期 / 时间窗**：`YYYY-MM-DD HH:MM ~ HH:MM`
- **影响范围 / 场景**：例如 `grab` / `559` / `双通道`
- **关联标识**：`serialNumber`（BJS 开头）、`serialId`（HT 开头）、`traceId`
- **风险等级**：`Fast` / `Standard` / `Strict`

## 2. 事实 vs 推断

### 已证实事实（附命令或日志出处）

- 证据 1：`[节点名] key=value` 或脚本输出摘要
- 证据 2：freshness 检查结果（本地 commit vs 线上版本）

### 待验证推断

- 推断 1：（尚未证实，标注验证方法）

## 3. 根因分析

- **直接触发原因**：
- **深层结构原因**（为什么现有门禁/测试/监控没挡住）：

## 4. 处置与回滚

- **止血/修复动作**：
- **回滚方案**：
- **上线观测指标**：

## 5. RSI 固化（必须落实到结构层）

- **pattern_key**：`domain-short-slug`
- **固化层级**：`hook` / `unit-test` / `eval` / `script-guard`（尽量避免仅写 `prose`）
- **新增产物路径**：例如 `tests/test_xxx.py` 或 `evals/scenarios.json`
- **reflect 命令**：
  `python runtime/pstack_cli.py rsi reflect --title "<标题>" --symptom "<现象>" --lesson "<教训>" --category "<层级>" --pattern-key "<pattern_key>"`
