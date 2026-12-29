---
name: principle-guard-context
description: "严守上下文预算：大文件、全量日志和长输出优先分流至子代理或 output_guard 临时文件。"
---

# principle-guard-context

上下文是稀缺工作内存，塞满垃圾必然降智。

## 规则

- 避免直接把长日志、大 JSON 或全仓搜索结果整段灌进对话。
- 超过 `20KB` 或 `200` 行的命令输出统一经 `output_guard` 落盘，只读取关键摘要与文件路径。
- 跨多文件/多模块的大规模只读调查优先拆给独立子代理，只回收结构化结论。
- 引用历史结论优先读取 `brain/index.md` 与对应短笔记，而非翻找整段旧会话。
