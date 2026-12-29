---
name: reflect
description: "将任务失败、纠错与新经验结构化沉淀至 brain/sessions 与 evals/corrections.jsonl。"
schedule: "after every session or task failure/correction"
---

# reflect

把每次踩坑和纠错立即转化为可检索、可统计的结构化记录。

## 执行命令

```bash
python runtime/pstack_cli.py rsi reflect --title "<标题>" --symptom "<现象>" --lesson "<根因与教训>" --category "<prose|brain-pattern|hook|unit-test|eval|script-guard>" --pattern-key "<domain-slug>"
```

## 约束

- 优先给同类问题复用稳定的 `pattern_key`，以便 `ruminate` 准确聚合并识别重复摩擦。
- 若教训已落入代码层（`hook` / `unit-test` / `eval` / `script-guard`），`reflect` 会自动标记 `promoted=true`。
- 严禁在 `symptom`、`lesson` 或 `evidence` 中写入明文凭据。
