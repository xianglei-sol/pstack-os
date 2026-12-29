"""gatekeeper 审计规则与 hooks 子进程冒烟测试。"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PSTACK_ROOT = Path(__file__).resolve().parents[1]
if str(PSTACK_ROOT) not in sys.path:
    sys.path.insert(0, str(PSTACK_ROOT))

from runtime import gatekeeper  # noqa: E402
from scripts import switch_host  # noqa: E402


def _make_clean_fixture(root: Path) -> None:
    """构建最小合规目录，用于逐项注入缺陷做负面断言。"""
    (root / "skills" / "demo").mkdir(parents=True, exist_ok=True)
    (root / "brain" / "sessions").mkdir(parents=True, exist_ok=True)
    (root / ".noodle").mkdir(parents=True, exist_ok=True)
    (root / "registry").mkdir(parents=True, exist_ok=True)
    (root / "evals").mkdir(parents=True, exist_ok=True)

    agents = "# 测试宪法\n\n最小规则。\n"
    (root / "AGENTS.md").write_text(agents, encoding="utf-8")
    (root / "CLAUDE.md").write_text(agents, encoding="utf-8")
    (root / "skills" / "demo" / "SKILL.md").write_text(
        "---\nname: demo\ndescription: Short demo skill.\n---\n\n# demo\n",
        encoding="utf-8",
    )
    (root / "brain" / "index.md").write_text(
        "# Brain\n\n<!-- AUTO-SESSIONS:START -->\n<!-- AUTO-SESSIONS:END -->\n",
        encoding="utf-8",
    )
    (root / ".noodle" / "mise.json").write_text(
        json.dumps(
            {
                "schemaVersion": 1,
                "generatedAt": "2026-12-29T00:00:00+08:00",
                "trustMode": "supervised",
                "scheduledSkills": [],
                "backlogSummary": {},
                "activeOrders": [],
                "rsiScorecard": {},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (root / "registry" / "resources.json").write_text(
        json.dumps({"schemaVersion": 1, "services": [], "secretKeys": []}, ensure_ascii=False),
        encoding="utf-8",
    )
    (root / "pstack.config.json").write_text(
        json.dumps(
            {
                "schemaVersion": 1,
                "trustMode": "supervised",
                "budgets": {
                    "agentsMaxBytes": 4096,
                    "skillFrontmatterMaxBytes": 12000,
                    "skillDescriptionMaxBytes": 1000,
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def _failed_checks(report: dict) -> dict[str, dict]:
    return {c["name"]: c for c in report["checks"] if not c["passed"]}


class TestGatekeeperAndHooks(unittest.TestCase):
    def test_real_pstack_os_passes_audit(self) -> None:
        report = gatekeeper.run_audit(PSTACK_ROOT)
        self.assertIn("passed", report)
        self.assertIn("checks", report)
        self.assertIn("scoreboard", report)
        self.assertTrue(
            report["passed"],
            msg=f"gatekeeper audit failed: {json.dumps(_failed_checks(report), ensure_ascii=False)}",
        )

    def test_synthetic_catches_secret_obsolete_oversized_broken_link_orphan(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root = Path(tmp)
            _make_clean_fixture(root)

            # 动态拼接敏感特征与过期用户名，确保测试源码本身不触发静态扫描。
            fake_token = "glsa_" + "A" * 16
            old_user = "lei" + "." + "xiang"
            (root / "leak.md").write_text(
                f"token={fake_token}\n"
                f"old=C:/Users/{old_user}/notes.md\n"
                "[死链](does-not-exist.md)\n",
                encoding="utf-8",
            )
            # 超过 4096B 的 AGENTS.md（同时保持与 CLAUDE.md 一致，仅触发预算问题）
            big_agents = "# Oversized\n" + ("规则条目\n" * 600)
            (root / "AGENTS.md").write_text(big_agents, encoding="utf-8")
            (root / "CLAUDE.md").write_text(big_agents, encoding="utf-8")

            # 未被 index.md 链接的孤儿笔记
            (root / "brain" / "orphan.md").write_text(
                "---\ndate: 2026-12-29\ntype: pattern\nstatus: active\n---\n\norphan\n",
                encoding="utf-8",
            )

            report = gatekeeper.run_audit(root)
            self.assertFalse(report["passed"])
            all_text = json.dumps(report["checks"], ensure_ascii=False)
            self.assertTrue(len(_failed_checks(report)) >= 4, msg=all_text)
            # 确保报告本身不回显任何明文 fake_token！
            self.assertNotIn(fake_token, all_text)
            self.assertIn("does-not-exist.md", all_text)
            self.assertIn("orphan", all_text)

    def test_hooks_subprocess_smoke(self) -> None:
        hooks_dir = PSTACK_ROOT / "hooks"
        # session_start.py 应正常输出会话简报并退出 0。
        r_start = subprocess.run(
            [sys.executable, str(hooks_dir / "session_start.py")],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(r_start.returncode, 0, msg=r_start.stderr)
        self.assertTrue(len(r_start.stdout.strip()) > 0)

        # pre_commit_guard.py 对 pstack-os 自身或 --help 冒烟应可正常启动。
        r_guard = subprocess.run(
            [sys.executable, str(hooks_dir / "pre_commit_guard.py"), "--help"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(r_guard.returncode, 0, msg=r_guard.stderr)

        # post_task_reflect.py --help 应退出 0。
        r_post = subprocess.run(
            [sys.executable, str(hooks_dir / "post_task_reflect.py"), "--help"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(r_post.returncode, 0, msg=r_post.stderr)

    def test_agy_hooks_json_and_adapter(self) -> None:
        # 由 switch_host 动态渲染全局/工作区 hooks.json，避免仓库内静态留存与全局叠加触发两次。
        rendered = switch_host.render_agy_hooks_json("hooks/agy_hook_adapter.py", "python")
        cfg = json.loads(rendered)
        # 验证 SessionStart 为平铺命令列表，PreToolUse 为 matcher + hooks 分组结构。
        session_handlers = cfg["pstack-session-brief"]["SessionStart"]
        self.assertIsInstance(session_handlers, list)
        self.assertEqual(session_handlers[0]["type"], "command")

        pre_groups = cfg["pstack-safety-gate"]["PreToolUse"]
        self.assertIsInstance(pre_groups, list)
        self.assertEqual(pre_groups[0]["matcher"], "run_command")
        self.assertIsInstance(pre_groups[0]["hooks"], list)

        adapter = PSTACK_ROOT / "hooks" / "agy_hook_adapter.py"

        # 1) session-start 返回合法 injectSteps.systemMessage
        r_ss = subprocess.run(
            [sys.executable, str(adapter), "--event", "session-start"],
            input="{}",
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(r_ss.returncode, 0, msg=r_ss.stderr)
        ss_out = json.loads(r_ss.stdout)
        ss_msg = ss_out["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("[pstack-session]", ss_msg)

        # 2) pre-tool-use 拦截高危破坏性 Git 命令并放行只读命令
        for dangerous_cmd in ("git push --force origin main", "git reset --hard HEAD~1"):
            payload = json.dumps({"toolCall": {"name": "run_command", "args": {"CommandLine": dangerous_cmd}}})
            r_pre = subprocess.run(
                [sys.executable, str(adapter), "--event", "pre-tool-use"],
                input=payload,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self.assertEqual(r_pre.returncode, 0, msg=r_pre.stderr)
            self.assertEqual(json.loads(r_pre.stdout)["decision"], "deny", msg=dangerous_cmd)

        safe_payload = json.dumps({"toolCall": {"name": "run_command", "args": {"CommandLine": "git status"}}})
        r_safe = subprocess.run(
            [sys.executable, str(adapter), "--event", "pre-tool-use"],
            input=safe_payload,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(r_safe.returncode, 0, msg=r_safe.stderr)
        self.assertEqual(json.loads(r_safe.stdout)["decision"], "allow")

        # 3) post-tool-use 输出空 JSON 对象 {}
        r_post = subprocess.run(
            [sys.executable, str(adapter), "--event", "post-tool-use"],
            input="{}",
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(r_post.returncode, 0, msg=r_post.stderr)
        self.assertEqual(json.loads(r_post.stdout), {})


if __name__ == "__main__":
    unittest.main()
