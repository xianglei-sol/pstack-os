---
name: principle-encode-in-structure
description: "RSI 核心原则：将重复纠错固化为 hook、单测、eval 或脚本门禁，而非不断膨胀提示词。"
---

# principle-encode-in-structure

同一个错误不靠口头提醒纠正第二次（Inverse Pyramid）。

## 固化优先级（从强到弱）

1. `script-guard`：放入 `runtime/gatekeeper.py` 或校验脚本，CI/audit 自动拦截。
2. `hook`：放入 `hooks/pre_commit_guard.py`，提交前硬阻断。
3. `unit-test`：写入 `tests/test_*.py`，回归即失败。
4. `eval`：写入 `evals/scenarios.json`，量化追踪路由与行为退化。
5. `brain-pattern` / `prose`：仅作为临时记录或难以自动化的人类判断备忘。

## 操作

将重复模式晋升至结构层后，运行：
`python runtime/pstack_cli.py rsi promote --pattern-key "<key>" --category "<hook|unit-test|eval|script-guard>" --artifact "<path>"`
