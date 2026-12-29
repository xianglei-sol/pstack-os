---
name: principle-fix-root-causes
description: "先复现再修根因；同一假设连续失败 2 次立即停手，回到证据层重查。"
---

# principle-fix-root-causes

修症状会制造下一个事故，修根因才能终结复发。

## 规则

1. **先复现**：用最小命令、测试或真实样本稳定触发问题；无法复现时不盲改生产代码。
2. **明确假设**：每次修改前用一句话写下“为什么这处修改能消除根因”。
3. **2 次失败即停**：同一假设连续失败 2 次，立刻停止叠补丁，回到日志、调用链、新鲜度检查重新取证。
4. **结构收口**：若根因暴露了缺失的门禁、断言或口径校验，协同 [principle-encode-in-structure](../principle-encode-in-structure/SKILL.md) 固化到代码层。
