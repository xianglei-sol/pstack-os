---
name: principle-laziness-protocol
description: "追求最小必要 diff：先做减法再做加法，优先删除冗余而非新增抽象。"
---

# principle-laziness-protocol

最好的代码是不需要写的代码。

## 规则

- **最小 diff**：只改解决当前目标所需的最小范围，不顺手“美化”无关文件。
- **先减后加**：优先删死代码、重复逻辑、过度封装与失效规则，再决定是否新增函数或模块。
- **复用优先**：先查现有工具、脚本、库与注册表（如 `lib/secrets.py`、`lib/output_guard.py`、`domain-ops-bridge`），禁止造第二套轮子。
- **克制抽象**：只有真实复现的重复才抽公共层，不为假想的未来需求预埋框架。
