# 小白从零上手指南（GitHub 克隆 → 安装 → 日常使用）

> 这份指南假设你**完全没学过 Agent 架构、不想背一堆 CLI 参数**。照着做 5 分钟就能跑起来，看完就知道：**哪些装完就全自动、哪些配一次定时就好、哪些才需要你开口。**
>
> 想查专业命令参数、Noodle 状态机或架构原理？看 [专业技术手册（PRODUCTION-USAGE-GUIDE.md）](PRODUCTION-USAGE-GUIDE.md)、[Antigravity 客户端指南（ANTIGRAVITY-CLIENT-GUIDE.md）](ANTIGRAVITY-CLIENT-GUIDE.md) 和 [架构与 RSI 原理（POTETO-ARCHITECTURE-AND-RSI.md）](POTETO-ARCHITECTURE-AND-RSI.md)。

---

## 一、3 分钟先搞懂：它到底帮你干啥？

把它想象成你给 AI 雇了一套**「老工程师工作手册 + 错题本 + 质检门禁」**：

- **工作手册（Agent 层）**：以后你不用每次叮嘱“先查原因再改代码”“别乱改别的文件”，只需要说一句 `/poteto-mode <你想干嘛>`，AI 自动按对应流程走。
- **质检门禁（项目 Harness 层）**：把 AI 容易忘的红线变成**自动拦截脚本**——比如乱打印密码、删测试断言、强推覆盖远端代码，都会被机器直接拦下来。
- **错题本（RSI 自我进化）**：AI 犯错被你纠正后，系统会记下来；**同一类坑犯 2 次**，就提醒你把它升级成一条自动拦截规则或测试，以后再也不会犯第二次。

---

## 二、从 GitHub 下载到启用（手把手 4 步）

> 前置条件：电脑已装 **Python 3** 和 **Git**。**不需要 `pip install` 任何第三方包**（全部使用 Python 自带标准库）。

### 第 1 步：把仓库克隆到本地（任意路径、任意文件夹名都行）

推荐仓库名 `pstack-os`（依赖环境变量 `PSTACK_OS_HOME`，不写死盘符或目录名）：

**Windows (PowerShell)**：
```powershell
git clone https://github.com/xianglei-sol/pstack-os.git D:\pstack-os
cd D:\pstack-os
```

**macOS / Linux (bash / zsh)**：
```sh
git clone https://github.com/xianglei-sol/pstack-os.git ~/pstack-os
cd ~/pstack-os
```

### 第 2 步：（可选）填入你自己的凭据

如果你只用通用编程功能（修 Bug、写功能、重构、调研），**跳过这一步**。

如果你要查公司内部系统（运行日志、ES、运维监控、配置中心等），**只**在本地新建或编辑：
- `<你的克隆目录>/.secrets/secrets.local.json` 或 `~/.ai-secrets/secrets.json`（已被 `.gitignore` 忽略，**永远不会被提交到 GitHub**）

格式示例（把 `<...>` 换成你自己的真实值，绝不要把真实值写进代码或发给 AI）：

```json
{
  "OBSERVABILITY_TOKEN": "<你的日志平台Token>",
  "MONITOR_API_TOKEN": "<你的运维监控Token>"
}
```

### 第 3 步：跑 **1 条命令**接入你的 AI 工具（自动写入 `PSTACK_OS_HOME`）

**Windows (PowerShell)**：
```powershell
# 先预览一下会改什么（-DryRun 不会真改动）
powershell -ExecutionPolicy Bypass -File scripts\switch-host.ps1 `
  -Targets "antigravity-global" -Mode symlink -InstallAgyHooks -SetEnv -DryRun

# 确认没问题后，去掉 -DryRun 正式启用（并自动设置 PSTACK_OS_HOME 环境变量）
powershell -ExecutionPolicy Bypass -File scripts\switch-host.ps1 `
  -Targets "antigravity-global" -Mode symlink -InstallAgyHooks -SetEnv
```

**macOS / Linux (bash / zsh)**：
```sh
# 设置环境变量（建议同时写入 ~/.zshrc 或 ~/.bashrc）
export PSTACK_OS_HOME="$PWD"
echo "export PSTACK_OS_HOME=\"$PWD\"" >> ~/.zshrc

# 先预览再正式启用（去掉 --dry-run 生效）
sh scripts/switch-host.sh --targets antigravity-global --mode symlink --install-agy-hooks --dry-run
sh scripts/switch-host.sh --targets antigravity-global --mode symlink --install-agy-hooks
```

> 如果你也用 Claude Code 或 Codex，把目标改成 `antigravity-global,claude,codex` 即可。

### 第 4 步：（可选）给你的业务代码仓库装上“提交前质检”

希望某个 Java/Python 业务仓库在 `git commit` 时自动拦截泄漏密码、删测试断言、忘写注释？每个仓库只需装一次：

**Windows (PowerShell)**：
```powershell
powershell -ExecutionPolicy Bypass -File scripts\install-pstack-hooks.ps1 `
  -RepoPath D:\projects\your-service -InstallHook
```

**macOS / Linux (bash / zsh)**：
```sh
sh scripts/install-pstack-hooks.sh --repo-path ~/projects/your-service --install-hook
```

**做完上面 4 步，新开一个 Antigravity 对话，就已经全部生效了！**

---

## 三、红绿灯清单：哪些全自动？哪些半自动？哪些需要你手动做？

这是最容易迷糊的地方，记住下面三盏灯就彻底清楚了：

### 🟢 绿灯：装好就**全自动运行**（你完全不用管）

| 自动发生什么 | 什么时候触发 | 帮你挡住什么风险 |
|---|---|---|
| **开场状态播报** | 每次新开 Antigravity 对话（`SessionStart` Hook） | 自动告诉你当前模式、有没有未处理的重复坑 |
| **高危 Git 命令硬拦截** | AI 试图执行 `git reset --hard` 或 `git push --force` 时（`PreToolUse` Hook） | 防止 AI 手滑丢代码或强推覆盖团队分支 |
| **提交前代码质检** | 业务仓每次 `git commit` 时（`pre-commit` Hook） | 拦截明文密码日志、崩溃临时文件、删除测试断言、提醒缺中文注释和排查日志 |
| **自动选剧本和原则** | 你说 `/poteto-mode <需求>` 后 | 自动判断该走修 Bug / 新功能 / 重构 / 线上排障等 9 套流程，不用你记剧本名 |
| **大结果防撑爆上下文** | 查日志/ES/报表返回超长内容时 | 自动落盘到系统临时目录，只把摘要给 AI 看 |
| **验证失败自动记错题** | Noodle 工单跑测试失败时 | 自动把失败原因记进 `brain/sessions/` 错题本 |

### 🟡 黄灯：配一次定时，或者偶尔说一声就行（**半自动**）

| 事情 | 多久做一次 | 你怎么做（完全不用背命令） |
|---|---|---|
| **每周 RSI 体检**（找重复坑 + 清理过期笔记 + 全仓健康检查） | 每周 1 次 | 在 Antigravity 里配一次 `/schedule`，或者周五直接对 AI 说：**“帮我做一次每周 RSI 体检，看看有没有重复踩的坑要转成自动规则。”** |

### 🔵 蓝灯：**真正需要你手动做**的只有 3 件小事（全用大白话！）

1. **干活前给目标**：对 AI 说 `/poteto-mode <你要做什么>`；如果是比较大的新功能，顺手加一句“做到什么样算完成”。
2. **AI 犯错被你纠正后，顺嘴说一句**：**“把这次教训 `reflect` 记进错题本。”**
   - 当 AI 提醒你“这个坑已经出现第 2 次了”，再说一句：**“把它 `promote` 成单元测试或拦截规则。”**
3. **高风险改动你来点头**：涉及线上配置、资金、权限、核心业务状态机（`Strict` 级）时，AI 会停下来给你看**回滚方案 + 上线观测指标**，确认没问题你回复“可以合并/继续”即可。

---

## 四、什么时候该做什么？（真实一周工作示例）

| 时间 / 场景 | 你只需说什么 | 后面谁干活 |
|---|---|---|
| **周一早上** | 直接开新对话干活 | 🟢 Hook 自动播报状态和未处理提醒 |
| **要修个 Bug** | `/poteto-mode 修复 xxx 报错，先复现再修，修完跑测试证明` | 🟢 自动走 `bug` 剧本 → 复现 → 根因 → 最小改动 → 自证 |
| **要做新功能** | `/poteto-mode 新增 xxx 功能，验收标准是 1)… 2)…` | 🟢 自动走 `feature` 剧本 → 对齐边界 → 写代码/注释/日志/单测 |
| **线上指标掉了** | `/poteto-mode 排查线上核心接口成功率下降，先别改代码` | 🟢 自动走 `incident` 剧本 → 查新鲜度 → 调监控/ES/日志取证 |
| **改完提交代码** | 正常 `git commit` | 🟢 `pre-commit` 自动质检，有问题会拦住并告诉你怎么改 |
| **AI 犯了个低级错** | “不对，应该是 xxx。把这次教训 reflect 记下来。” | 🔵 你开口 → AI 自动落盘错题本并更新索引 |
| **周五下班前** | “帮我做每周 RSI 体检” | 🟡 AI 自动跑 `ruminate` + `meditate` + `audit`，告诉你有没有需要固化的重复坑 |

---

## 五、小白高频 5 问 FAQ

1. **Q：克隆下来我需要先跑一遍 `audit`、`evals`、`unittest` 吗？**
   - **平时不用！** 只有当你自己改了这个仓库的规则/脚本/代码，或者刚从 GitHub `git pull` 更新大版本后，对 AI 说一句“帮我体检一下 `pstack-os`”就行。
2. **Q：我不小心把某个业务技能或规则关掉/改坏了怎么办？**
   - 因为都在 Git 里，随时对 AI 说“帮我检查 `$PSTACK_OS_HOME` 的健康度”即可定位，或用 `git status` / `git diff` 回看改动。
3. **Q：换了台电脑，或者同事想用这套东西怎么办？**
   - 同事只需重新走一遍上面 **第 1～3 步**，把凭据换成他自己的 `.secrets/secrets.local.json` 就行，**不会互相泄漏密码**。
4. **Q：我想看 AI 记下来的错题本在哪里？**
   - 全部保存在 `$PSTACK_OS_HOME/brain/`（纯 Markdown 文件）。推荐直接用 **Obsidian** 打开这个文件夹，点开 [brain/index.md](../brain/index.md) 就能看到双链知识图谱。
5. **Q：专业命令行用法、Noodle 多任务队列和底层原理去哪看？**
   - 命令速查与高级用法 → [PRODUCTION-USAGE-GUIDE.md](PRODUCTION-USAGE-GUIDE.md)
   - 土豆姐三支柱架构与 RSI 原理 → [POTETO-ARCHITECTURE-AND-RSI.md](POTETO-ARCHITECTURE-AND-RSI.md)
