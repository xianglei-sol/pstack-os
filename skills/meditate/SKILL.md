---
name: meditate
description: "审计 brain/ 记忆库的孤岛笔记、过期条目与断链 wikilink，并安全归档至 brain/.archive/。"
schedule: "weekly maintenance"
---

# meditate

定期清理记忆库熵增，保证 `brain/` 精炼可信、零孤岛、零断链。

## 执行命令

```bash
# 先干跑巡检
python runtime/pstack_cli.py rsi meditate --stale-days 30
# 确认后执行归档（仅移动至 brain/.archive/，不直接删除）
python runtime/pstack_cli.py rsi meditate --stale-days 30 --apply-prune
```

## 约束

- `brain/index.md` 与 `brain/.archive/**` 不参与孤岛检测。
- 发现孤岛笔记时，优先判断是挂回 `brain/index.md` 还是标为 `status: stale` 归档。
- 归档后运行 `python runtime/pstack_cli.py audit` 确认零断链。
