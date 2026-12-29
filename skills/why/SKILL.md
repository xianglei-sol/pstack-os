---
name: why
description: "只读考据架构意图、历史约束与 git 提交动机。"
---

# why

回答“当初为什么这么写”，避免无知重构踩回旧坑。

## 步骤

1. 检索 `brain/decisions/`、`brain/principles/` 与代码中的中文 Why 注释。
2. 查阅相关文件的 `git log` / `git blame` / 关联测试与 evals，还原历史约束与权衡。
3. 明确指出：哪些约束**仍然有效**（不可破坏），哪些可能已过期（需核验）。
4. 全程只读，结论附精确 commit 或文件出处。
