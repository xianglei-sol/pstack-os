# pstack-os 专业技术手册（CLI 与运维对照）

> 面向熟悉命令行的工程师，与 [pstack_cli.py](../runtime/pstack_cli.py) 全量参数逐项对齐。如果你是第一次使用或不想记命令，请优先看 [小白从零上手指南（BEGINNER-GUIDE.md）](BEGINNER-GUIDE.md)。

---

## 一、统一单仓结构与分工

```text
你的需求（自然语言 / /poteto-mode <意图>）
        │
        ▼
┌─────────────────────────────────────────────────────────────┐
│  Agent 层（/ → 全局宿主）                       │
│  1. /poteto-mode 路由 → 命中 9 套 Playbook + 8 个 principle  │
│  2. 22 个技能并存（19 工程/RSI + 14 通用工程，零重名）   │
│  3. 遇到内部系统 → domain-ops-bridge / 业务技能安全只读脚本   │
│  4. 结束/失败 → RSI（reflect → ruminate → meditate → promote）│
└──────────────────────────┬──────────────────────────────────┘
                           │ 作用在
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  项目 Harness 层（业务仓库，如 <业务仓库路径>）   │
│  • .git/hooks/pre-commit（pre_commit_guard + diff_hygiene） │
│  • 单测 / 集成测 / ArchUnit / CI / 项目 AGENTS.md / atlas    │
└─────────────────────────────────────────────────────────────┘
```

---

## 二、触发机制总表（自动 / 定时 / 手动）

| 能力 / 环节 | 触发类型 | 实际入口 |
|---|---|---|
| 日常 9 套 Playbook + 8 个 `principle-*` | 自动路由 | 只需 `/poteto-mode <意图>`（内部调用 `pstack_cli.py route`） |
| 6 个工程微技能（`how`/`why`/`architect`/`interrogate`/`arena`/`unslop`） | 按需点名 | 仅需覆盖默认行为时显式指定 |
| Antigravity 会话简报 & 高危 Git 拦截 | **全自动** | [.agents/hooks.json](../.agents/hooks.json) → `agy_hook_adapter.py` |
| Git 提交前质量门禁 | **全自动** | [install-pstack-hooks.ps1](../scripts/install-pstack-hooks.ps1) → `pre_commit_guard.py` + `check_diff_hygiene.py` |
| Noodle `verify` 失败记账 | **全自动** | `verify_order` 失败自动标 `rejected` 并触发 `rsi_engine.reflect` |
| `ruminate` / `meditate` 定期巡检 | **定时自动** | 推荐 Antigravity `/schedule` 或 Windows 任务计划每周运行 |
| `reflect` / `promote` / `meditate --apply-prune` / `Strict` 合并 | **人工确认** | 自然语言或下方 CLI，作为安全阀保留人类审批 |

---

## 三、安装、审计与宿主同步

```powershell
# 1) 全量结构/预算/死链/凭据状态审计（绝不打印明文）
python /runtime\pstack_cli.py audit

# 2) 检查 内置桥接工具与凭据完备度（仅报 OK / MISSING）
python /runtime\pstack_cli.py bridge list
python /runtime\pstack_cli.py bridge status

# 3) 跑通根单测与 15 个回归 Eval
python -m unittest discover -s /tests -p "test_*.py" -v
python /evals\run_evals.py

# 4) 同步到宿主（先 -DryRun 预览，去掉 -DryRun 生效；-SetEnv 写入用户级 PSTACK_OS_HOME）
powershell -ExecutionPolicy Bypass -File scripts\switch-host.ps1 `
  -Targets "antigravity-global,claude,codex" -Mode symlink -InstallAgyHooks -SetEnv -DryRun

# macOS / Linux 等价命令
export PSTACK_OS_HOME="$PWD"
sh scripts/switch-host.sh --targets antigravity-global,claude,codex --mode symlink --install-agy-hooks --dry-run

# 5) 给业务 Java/Python 仓库追加 pre-commit 守卫（不覆盖原钩子）
powershell -ExecutionPolicy Bypass -File scripts\install-pstack-hooks.ps1 `
  -RepoPath <业务仓库路径> -InstallHook -DryRun

# macOS / Linux 等价命令
sh scripts/install-pstack-hooks.sh --repo-path <业务仓库路径> --install-hook --dry-run
```

> 凭据仅写入 `/.secrets\secrets.local.json`、`~/.ai-secrets/secrets.json` 或同名环境变量。

---

## 四、`/poteto-mode` 路由与 9 套剧本模板

```powershell
python /runtime\pstack_cli.py route --task "线上核心订单成功率下降排查" --json
```

| 场景 | 命中剧本 | 推荐开场白 |
|---|---|---|
| 线上指标异常 | `incident` (`strict`) | `/poteto-mode 线上<现象>排查：先查新鲜度再按 监控→ES→日志平台→配置中心 取证，先不改代码。` |
| 修 Bug | `bug` (`standard`) | `/poteto-mode 修复 <模块> <报错>：先复现再查根因，连续 2 次假设失败即停，最小补丁后自证。` |
| 新功能 | `feature` (`standard`) | `/poteto-mode 实现 <功能>：验收标准（苹果派）为 <1/2/3>，先对齐边界再拆原子步骤与单测。` |
| 重构 | `refactor` (`standard`) | `/poteto-mode 重构 <模块>：先补行为测试，优先删冗余，保持契约不变。` |
| 性能排查 | `perf` (`standard`) | `/poteto-mode 优化 <接口> 耗时：先测基线，定位热点后给前后实测对比。` |
| 只读调研 | `investigation` (`fast`) | `/poteto-mode 只读调研 <问题>：禁改文件，给调用链、行号证据与不确定项。` |
| 多模块并行 | `orchestrate` (`standard`) | `/swarm /poteto-mode 多阶段编排并行推进 <A/B/C>：按目录隔离，设独立 verifier。` |
| 交付收尾 | `shipping` (`strict`) | `/poteto-mode 交付合并 PR 前收尾：unslop → pre-commit → Proof of Work + Strict 回滚观测。` |
| 模糊需求 | `figure-it-out` (`fast`) | `/poteto-mode <想法>：先用 /grill-me 一次问一个问题对齐边界。` |

---

## 五、RSI（递归自我进化）全命令

```powershell
# 1) 单次踩坑/纠错落盘（若 --category 为 hook/unit-test/eval/script-guard，自动标 promoted=true）
python /runtime\pstack_cli.py rsi reflect `
  --title "重试分支漏打 traceId" `
  --symptom "日志平台按订单号检索缺失重试轨迹" `
  --lesson "重试分支必须打印 [order-retry] traceId=... reason=..." `
  --category prose `
  --pattern-key retry-missing-trace-id

# 2) 反刍挖矿（聚合重复 >= 2 次未晋升模式 + 扫描 git fix/revert 簇 -> 幂等入队 .noodle/backlog.json）
python /runtime\pstack_cli.py rsi ruminate --days 14 --repo <业务仓库路径> --write-backlog

# 3) 结构化晋升（--target-category 仅允许 hook / unit-test / eval / script-guard）
python /runtime\pstack_cli.py rsi promote `
  --pattern-key retry-missing-trace-id `
  --target-category script-guard `
  --artifact /scripts\check_diff_hygiene.py

# 4) 记忆库反熵巡检与归档（不硬删除，迁移至 brain/.archive/）
python /runtime\pstack_cli.py rsi meditate --stale-days 30
python /runtime\pstack_cli.py rsi meditate --stale-days 30 --apply-prune

# 5) 查看 RSI 健康记分牌
python /runtime\pstack_cli.py rsi scorecard
```

---

## 六、Noodle 厨房编排与 Trust Mode（L1–L4）

```powershell
python /runtime\pstack_cli.py noodle mise
python /runtime\pstack_cli.py noodle backlog-add `
  --title "补齐重试超时日志断言" --skill bug --priority high --risk-tier fast `
  --owner-path "tests/test_occupy.py" --verify-cmd "python -m unittest tests/test_occupy.py"
python /runtime\pstack_cli.py noodle schedule --max-orders 3
python /runtime\pstack_cli.py noodle dispatch --order-id <ORDER_ID> --repo <业务仓库路径> --use-worktree
python /runtime\pstack_cli.py noodle verify --order-id <ORDER_ID>
python /runtime\pstack_cli.py noodle merge --order-id <ORDER_ID> --approved-by YOUR_USER
```

| 等级 | `trustMode`（在 [pstack.config.json](../pstack.config.json) 配置） | 放行规则 |
|---|---|---|
| L1 | `manual` | 始终阻断自动合并 |
| L2（默认） | `supervised` | `verified` 且提供 `--approved-by` 才放行 |
| L3 | `auto` | `verified` 且 `risk_tier != strict` 自动放行；`strict` 仍拦截 |
| L4 | 定时 `ruminate` + `auto` | RSI 代码强制率 ≥ 80% 时常规维护半自动闭环 |

---

## 七、`domain-ops-bridge` 业务运维桥接（8 工具）

```powershell
python /runtime\pstack_cli.py bridge run freshness -- --all-registered
python /runtime\pstack_cli.py bridge run diff-hygiene -- --repo <业务仓库路径>
python /runtime\pstack_cli.py bridge run verify-指标口径 -- --help
python /runtime\pstack_cli.py bridge run logs -- --help
python /runtime\pstack_cli.py bridge run es -- --help
python /runtime\pstack_cli.py bridge run report -- --help
python /runtime\pstack_cli.py bridge run config -- --help
python /runtime\pstack_cli.py bridge run audit -- audit
```

---

## 八、生命周期 Hook 入口

```powershell
python /runtime\pstack_cli.py hook session-start
python /runtime\pstack_cli.py hook pre-commit -- --repo <业务仓库路径>
python /runtime\pstack_cli.py hook post-task -- --help
python /hooks\agy_hook_adapter.py --event session-start
python /hooks\agy_hook_adapter.py --event pre-tool-use
```

---

## 九、维护红线指标

| 指标 | 目标 | 检查命令 |
|---|---|---|
| `AGENTS.md` / `CLAUDE.md` | ≤ 4096B 且字节一致 | `pstack_cli.py audit` |
| 22 个 Skill YAML frontmatter 总量 | ≤ 12000B（单 `description` ≤ 1000B） | `pstack_cli.py audit` |
| `brain/` 孤儿笔记 / 断链 | `0` / `0` | `pstack_cli.py rsi meditate` |
| RSI 代码强制率 / 未晋升重复 | ≥ 80% / `0` | `pstack_cli.py rsi scorecard` |
| 回归评估集 [scenarios.json](../evals/scenarios.json) | 15/15 通过 | `python /evals\run_evals.py` |
| 凭据与过期路径泄漏 | `0` | `pstack_cli.py audit` |
