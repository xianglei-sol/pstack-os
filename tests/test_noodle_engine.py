"""Noodle 厨房编排引擎（mise / backlog / schedule / dispatch / verify / merge）测试。"""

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

from runtime import noodle_engine  # noqa: E402


def _init_noodle_root(root: Path, trust_mode: str = "supervised") -> None:
    (root / ".noodle").mkdir(parents=True, exist_ok=True)
    (root / "brain" / "sessions").mkdir(parents=True, exist_ok=True)
    (root / "evals").mkdir(parents=True, exist_ok=True)
    (root / "skills" / "reflect").mkdir(parents=True, exist_ok=True)
    (root / "skills" / "reflect" / "SKILL.md").write_text(
        "---\n"
        "name: reflect\n"
        "description: Persist session lessons.\n"
        'schedule: "after every session"\n'
        "---\n\n# reflect\n",
        encoding="utf-8",
    )
    (root / "brain" / "index.md").write_text(
        "# Brain\n\n<!-- AUTO-SESSIONS:START -->\n<!-- AUTO-SESSIONS:END -->\n",
        encoding="utf-8",
    )
    (root / ".noodle" / "backlog.json").write_text(
        json.dumps({"schemaVersion": 1, "items": []}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (root / ".noodle" / "orders.json").write_text(
        json.dumps({"schemaVersion": 1, "orders": []}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (root / "pstack.config.json").write_text(
        json.dumps(
            {
                "schemaVersion": 1,
                "trustMode": trust_mode,
                "noodle": {"maxConcurrentOrders": 3},
                "rsi": {"staleDays": 30, "repeatThreshold": 2, "targetCodeEnforcedPct": 80},
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def _create_git_repo_with_commit(repo_dir: Path) -> None:
    """初始化包含 1 个初始提交的临时 Git 仓库，用于验证 worktree 派发。"""
    repo_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", str(repo_dir)], check=True, capture_output=True, text=True)
    subprocess.run(
        ["git", "-C", str(repo_dir), "config", "user.email", "test@example.com"],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["git", "-C", str(repo_dir), "config", "user.name", "Test Bot"],
        check=True,
        capture_output=True,
        text=True,
    )
    (repo_dir / "README.md").write_text("# Demo\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo_dir), "add", "README.md"], check=True, capture_output=True, text=True)
    subprocess.run(
        ["git", "-C", str(repo_dir), "commit", "-m", "chore: initial commit"],
        check=True,
        capture_output=True,
        text=True,
    )


class TestNoodleEngine(unittest.TestCase):
    def test_discover_scheduled_skills_and_build_mise(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root = Path(tmp)
            _init_noodle_root(root)
            skills = noodle_engine.discover_scheduled_skills(root)
            self.assertEqual(len(skills), 1)
            self.assertEqual(skills[0]["skill"], "reflect")

            mise = noodle_engine.build_mise(root, write=True)
            for key in (
                "schemaVersion",
                "generatedAt",
                "trustMode",
                "scheduledSkills",
                "backlogSummary",
                "activeOrders",
                "rsiScorecard",
            ):
                self.assertIn(key, mise)
            self.assertTrue((root / ".noodle" / "mise.json").exists())

    def test_add_backlog_dedupe_and_schedule_owner_overlap(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root = Path(tmp)
            _init_noodle_root(root)

            a1 = noodle_engine.add_backlog(
                root,
                title="任务A",
                skill="bug",
                priority="high",
                owner_paths=["src/occupy/"],
                dedupe_key="task-a",
            )
            a2 = noodle_engine.add_backlog(
                root,
                title="任务A重复",
                skill="bug",
                priority="high",
                owner_paths=["src/occupy/"],
                dedupe_key="task-a",
            )
            # dedupe_key 相同时必须复用已有活跃条目。
            self.assertEqual(a1["id"], a2["id"])

            noodle_engine.add_backlog(
                root,
                title="任务B路径冲突",
                skill="feature",
                priority="normal",
                owner_paths=["src/occupy/retry.py"],
            )
            noodle_engine.add_backlog(
                root,
                title="任务C独立路径",
                skill="refactor",
                priority="normal",
                owner_paths=["src/metrics/"],
            )

            sched = noodle_engine.schedule_orders(root, max_orders=3)
            self.assertEqual(len(sched["scheduled"]), 2)
            self.assertEqual(len(sched["deferred"]), 1)
            self.assertEqual(sched["active_count"], 2)

    def test_dispatch_dry_run_and_real_git_worktree(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root = Path(tmp)
            _init_noodle_root(root)
            repo = root / "sample-repo"
            _create_git_repo_with_commit(repo)

            noodle_engine.add_backlog(
                root,
                title="干跑派发",
                skill="investigation",
                owner_paths=["docs/"],
            )
            noodle_engine.add_backlog(
                root,
                title="隔离工作树派发",
                skill="feature",
                owner_paths=["src/"],
            )
            sched = noodle_engine.schedule_orders(root, max_orders=2)
            dry_order = sched["scheduled"][0]
            wt_order = sched["scheduled"][1]

            d1 = noodle_engine.dispatch_order(
                root,
                dry_order["id"],
                repo_path=repo,
                use_worktree=False,
                dry_run=True,
            )
            self.assertEqual(d1["status"], "dispatched")

            d2 = noodle_engine.dispatch_order(
                root,
                wt_order["id"],
                repo_path=repo,
                use_worktree=True,
                dry_run=False,
            )
            self.assertEqual(d2["status"], "dispatched")
            wt_path = root / ".noodle" / "worktrees" / wt_order["id"]
            self.assertTrue(wt_path.exists())

            # 清理 worktree 引用，降低 Windows 文件句柄残留风险。
            subprocess.run(
                ["git", "-C", str(repo), "worktree", "remove", "--force", str(wt_path)],
                capture_output=True,
                text=True,
            )

    def test_verify_pass_and_fail_triggers_auto_reflect(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root = Path(tmp)
            _init_noodle_root(root)

            py = sys.executable
            noodle_engine.add_backlog(
                root,
                title="可验证通过",
                skill="feature",
                owner_paths=["a/"],
                verify_cmd=f'"{py}" -c "print(\'ok\')"',
            )
            noodle_engine.add_backlog(
                root,
                title="验证失败触发反思",
                skill="bug",
                owner_paths=["b/"],
                verify_cmd=f'"{py}" -c "import sys; print(\'boom\'); sys.exit(2)"',
            )
            sched = noodle_engine.schedule_orders(root, max_orders=2)
            ok_id = sched["scheduled"][0]["id"]
            fail_id = sched["scheduled"][1]["id"]

            noodle_engine.dispatch_order(root, ok_id, dry_run=True)
            v_ok = noodle_engine.verify_order(root, ok_id, cwd=root)
            self.assertEqual(v_ok["status"], "verified")

            noodle_engine.dispatch_order(root, fail_id, dry_run=True)
            v_fail = noodle_engine.verify_order(root, fail_id, cwd=root)
            self.assertEqual(v_fail["status"], "rejected")

            corrections = root / "evals" / "corrections.jsonl"
            self.assertTrue(corrections.exists())
            lines = [json.loads(x) for x in corrections.read_text(encoding="utf-8").splitlines() if x.strip()]
            self.assertEqual(len(lines), 1)
            self.assertEqual(lines[0]["pattern_key"], "order-verify-bug")

    def test_merge_order_trust_mode_gates(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root = Path(tmp)
            _init_noodle_root(root, trust_mode="supervised")
            py = sys.executable

            noodle_engine.add_backlog(
                root,
                title="普通任务",
                skill="feature",
                risk_tier="fast",
                owner_paths=["x/"],
                verify_cmd=f'"{py}" -c "print(\'pass\')"',
            )
            noodle_engine.add_backlog(
                root,
                title="高风险严格任务",
                skill="shipping",
                risk_tier="strict",
                owner_paths=["y/"],
                verify_cmd=f'"{py}" -c "print(\'pass\')"',
            )
            sched = noodle_engine.schedule_orders(root, max_orders=2)
            fast_id = sched["scheduled"][0]["id"]
            strict_id = sched["scheduled"][1]["id"]

            noodle_engine.dispatch_order(root, fast_id, dry_run=True)
            noodle_engine.verify_order(root, fast_id, cwd=root)
            noodle_engine.dispatch_order(root, strict_id, dry_run=True)
            noodle_engine.verify_order(root, strict_id, cwd=root)

            # manual 模式始终阻断自动/人工快捷合并
            m_manual = noodle_engine.merge_order(root, fast_id, approved_by="alice", trust_mode="manual")
            self.assertFalse(m_manual["merged"])
            self.assertEqual(m_manual["trust_mode"], "manual")

            # supervised 缺少 approved_by 时阻断
            m_sup_block = noodle_engine.merge_order(root, fast_id, approved_by=None, trust_mode="supervised")
            self.assertFalse(m_sup_block["merged"])

            # auto 模式允许已验证的非 strict 工单，但阻断 strict 工单
            m_auto_strict = noodle_engine.merge_order(root, strict_id, trust_mode="auto")
            self.assertFalse(m_auto_strict["merged"])

            m_auto_ok = noodle_engine.merge_order(root, fast_id, trust_mode="auto")
            self.assertTrue(m_auto_ok["merged"])

            # supervised 提供 approved_by 时可放行 strict 工单
            m_sup_ok = noodle_engine.merge_order(root, strict_id, approved_by="owner", trust_mode="supervised")
            self.assertTrue(m_sup_ok["merged"])


if __name__ == "__main__":
    unittest.main()
