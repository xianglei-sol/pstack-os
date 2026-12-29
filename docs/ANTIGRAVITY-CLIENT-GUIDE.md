# Google Antigravity 客户端配置、使用与进阶指南

本指南基于 Antigravity 官方机制整理，并与本仓库（`pstack-os`）无缝衔接；通过环境变量 **`PSTACK_OS_HOME`** 支持 Windows / macOS / Linux 任意克隆路径。

- 零基础安装看 [小白从零上手指南（BEGINNER-GUIDE.md）](BEGINNER-GUIDE.md)
- 命令参数对照看 [专业技术手册（PRODUCTION-USAGE-GUIDE.md）](PRODUCTION-USAGE-GUIDE.md)

---

## 一、选对客户端形态（一套配置全端通用）

| 形态 | 适用场景 | 特点 |
|---|---|---|
| **Antigravity App（桌面端，主力推荐）** | 多项目并行、`/swarm`、定时巡检、长会话编排 | 左侧管理 Projects / Scheduled Tasks / Plugins / Settings，右侧辅助窗实时看 Subagents、后台任务、Artifacts 与文件变更 |
| **Antigravity CLI（`agy`）** | 终端重度用户、快捷脚本流、SSH/Linux 服务器 | 终端 TUI 启动（`agy`），配置在 `~/.gemini/antigravity-cli/settings.json`，内置 `/help`、`/usage`、`/plugin` |
| **IDE 插件 / Antigravity IDE** | IntelliJ IDEA / VS Code 边写边改 | 支持 Tab 预测补全、`Ctrl+I` / `⌘+I` 行内改写、侧边栏 Agent、行内 Diff 审批与报错一键修复 |

三端共享全局目录 **`~/.gemini/config/`** 与项目内 **`.agents/`**，同步一次全端生效。

---

## 二、客户端推荐配置（5 分钟配到最稳）

### 1. 模型选择（Model Selection）
- **`Orchestrator`（日常主力推荐）**：自动用强推理模型做规划（如 Gemini 4 Neon / Carbon），快速模型执行代码和命令（如 Hydrogen），质量与速度/额度最平衡。
- **`Gemini 4 Neon`（High / Extra）**：复杂架构设计、疑难根因定位、高风险代码评审时手动切上去。
- **`Gemini 4 Hydrogen`**：轻量问答、简单改动、节省额度时使用。

### 2. 安全与沙箱策略

| 设置项 | 推荐值 | 原因 |
|---|---|---|
| **Tool Execution Policy** | **`proceed-in-sandbox`** | 沙箱内编译/单测/脚本自动放行；涉及外网或越权目录自动弹窗确认 |
| **Terminal Sandbox** | **开启（On）** | 防止命令误删工作区外文件或意外外联 |
| **Non-Workspace File Access** | **`ask`** | 跨目录读写需人工确认，守住作用域边界 |
| **Internet Access Policy** | **`ask`**（按需 `allow`） | 防止未经授权的外网请求 |
| **Command Allowlist / Denylist** | `git status` / `git diff` / 测试命令加白；`git push --force` / `rm -rf` 加黑 | 减少重复弹窗，同时物理锁死高危操作 |

> **Project-Level Settings（项目级覆盖）**：每个项目可单独覆盖全局策略（优先级高于全局）。个人工具仓可放宽到沙箱内自动执行，生产配置仓建议设为 `request-review`。

### 3. 挂载本仓库（Windows / macOS / Linux）

**Windows (PowerShell)**：
```powershell
powershell -ExecutionPolicy Bypass -File scripts\switch-host.ps1 `
  -Targets "antigravity-global" -Mode symlink -InstallAgyHooks -SetEnv
```

**macOS / Linux (bash / zsh)**：
```sh
export PSTACK_OS_HOME="$PWD"
echo "export PSTACK_OS_HOME=\"$PWD\"" >> ~/.zshrc   # bash 用户改为 ~/.bashrc
sh scripts/switch-host.sh --targets antigravity-global --mode symlink --install-agy-hooks
```

**加载优先级（高 → 低）**：`项目 .agents/ 与沿途 AGENTS.md` > `项目 skills.json` > `全局 ~/.gemini/config/` > `内置能力`（规则自动去重，单文件上限 `24KB`，Skills 走渐进披露）。

---

## 三、日常高效使用方法（4 招）

1. **`@` 精准挂载上下文**：输入框敲 `@`，直接挂载文件/文件夹、历史对话、终端会话、规则或 MCP 工具，避免全仓乱搜浪费上下文。
2. **直接贴图 / 拖文件**：UI 错位、报错弹窗、架构图、Excel 报表直接粘贴或拖入输入框。
3. **6 个最高频斜杠命令**：
   - `/plan`：跨模块改动前先出完整计划，确认再动工；
   - `/grill-me`：需求模糊时一次问 1 个问题挖清边界；
   - `/compact`：对话变长变慢时压缩历史上下文，不必重开窗口；
   - `/browser`：前端联调、JS 动态页面与截图验收；
   - `/learn`：刚纠正 AI 一个习惯后持久化沉淀；
   - `/poteto-mode`：任意非平凡任务统一入口，自动路由至 9 套剧本与 8 条原则。
4. **善用右侧辅助窗与通知**：打开 **Settings → Notifications**，长任务跑完自动弹窗提醒；在 **Files Changed** 实时审阅 Diff。

---

## 四、进阶与高级用法（5 招）

### 1. 多 Agent 并行作战（`/swarm` / `/boost` / `/goal`）
- **`/swarm <目标>`**：适合可按目录清晰拆分的任务，拉起共享消息板、多工人并行 + 独立只读 `verifier` 互查验收。
- **`/boost <复杂任务>`**：高难度研发/调研，强制深度思考、多视角论证与严格验证。
- **`/goal <长目标>`**：过夜或长周期任务，持续推进直到达成验收标准。

### 2. 定时后台巡检（`/schedule` & Scheduled Tasks）
在左侧 **Scheduled Tasks** 或对话框里用 `/schedule` 配置 Cron：
- 每周五 17:00 自动跑一次 RSI 体检（`ruminate --write-backlog` + `meditate` + `audit`）；
- 每天 09:00 生成晨间简报（按需自定义定时任务）。
- 可开启 **Settings → App Settings → Run in background / Keep computer awake** 防止休眠中断。

### 3. 生命周期 Hooks（`~/.gemini/config/hooks.json` 或 `.agents/hooks.json`）
Antigravity 支持 6 个生命周期事件：`SessionStart`、`PreToolUse`、`PostToolUse`、`PreInvocation`、`PostInvocation`、`Stop`。本仓库通过 [switch_host.py](../scripts/switch_host.py)（安装到全局 `~/.gemini/config/hooks.json`）与 [agy_hook_adapter.py](../hooks/agy_hook_adapter.py) 内置：
- `SessionStart`：自动播报模式、活跃工单与 RSI 健康度；
- `PreToolUse`：拦截 `git reset --hard` 与 `git push --force`（以 `exit 0 + {"decision":"deny"}` 生效）。

### 4. 接入自定义 MCP 服务器（`~/.gemini/config/mcp_config.json`）
支持本地 **Stdio** 与远程 **Streamable HTTP**（不支持旧版纯 SSE）：
```json
{
  "mcpServers": {
    "local-tool": {
      "command": "python3",
      "args": ["/path/to/my_mcp_server.py"],
      "env": { "READONLY": "true" }
    },
    "remote-http-mcp": {
      "url": "https://mcp.example.com/mcp"
    }
  }
}
```
配置后在界面 **More (`...`) → MCP Servers** 检查连接状态与工具列表。

### 5. 打包团队 Plugin 一键分发
把 `plugin.json`、`rules/AGENTS.md`、`skills/*/SKILL.md`、根目录 `hooks.json` 与可选 `mcp_config.json` 放进同一目录，同事一行 `agy plugin install <git-url>` 即可整包启用。

---

## 五、黄金组合速查

| 场景 | 推荐组合 |
|---|---|
| 常规开发 / 修 Bug / 排障 | `Orchestrator` + `proceed-in-sandbox` + `/poteto-mode <意图>` + `@文件` |
| 模糊大需求动笔前 | `/grill-me` 对齐边界 → `/plan` 审计划 → 开干 |
| 多模块大重构 | `/swarm` 分目录并行 + 独立 `verifier` + 业务仓 `pre-commit` 守卫 |
| 跨天 RSI 自我进化 | `/schedule` 每周跑 `ruminate` / `meditate` + 踩坑时顺嘴说 `reflect` |
| 高风险 `Strict` 改动 | 切 `Gemini 4 Neon (High)` + 独立上下文 `interrogate` 审查 + 必附回滚与观测指标 |
