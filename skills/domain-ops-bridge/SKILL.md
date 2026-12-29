---
name: domain-ops-bridge
description: "只读桥接 $PSTACK_OS_HOME 运维与质量脚本（仓库新鲜度、diff 卫生、全仓审计），可扩展自定义工具。"
schedule: "on-demand or nightly read-only health check"
---

# domain-ops-bridge（领域运维桥接）

通过 [pstack_cli.py](../../runtime/pstack_cli.py) 安全调用仓库内置或用户扩展的只读脚本，自动继承：

- `lib/secrets.py`（凭据零明文，只输出 `OK` / `MISSING`）
- `lib/output_guard.py`（大输出自动落盘临时文件，防止上下文爆炸）

## 内置工具

- `freshness`：检查已注册服务本地 Git 仓库新鲜度（防旧分支误判线上版本）
- `diff-hygiene`：跨仓库代码卫生自检（敏感日志、临时文件、中文注释、排查日志、文档联动、删断言）
- `audit`：调用 `pstack_cli.py audit` 做结构、预算、死链、记忆库与凭据完整度审计

## 用法

```sh
python "$PSTACK_OS_HOME/runtime/pstack_cli.py" bridge list
python "$PSTACK_OS_HOME/runtime/pstack_cli.py" bridge status
python "$PSTACK_OS_HOME/runtime/pstack_cli.py" bridge run freshness -- --help
python "$PSTACK_OS_HOME/runtime/pstack_cli.py" bridge run diff-hygiene -- --repo <repo>
```

> 若要接入企业内部监控/日志/配置中心脚本，只需在 `runtime/business_bridge.py` 的 `TOOLS` 字典追加只读入口，并在 `registry/resources.json` 登记无密元数据与 `secretKeys`。
