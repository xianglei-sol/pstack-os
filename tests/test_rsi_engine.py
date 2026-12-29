"""RSI 闭环引擎（reflect / ruminate / meditate / promote / scorecard）端到端测试。"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

PSTACK_ROOT = Path(__file__).resolve().parents[1]
if str(PSTACK_ROOT) not in sys.path:
    sys.path.insert(0, str(PSTACK_ROOT))

from runtime import rsi_engine  # noqa: E402


def _init_minimal_root(root: Path) -> None:
    """构造最小可用的 pstack-os 临时目录骨架。"""
    (root / "brain" / "sessions").mkdir(parents=True, exist_ok=True)
    (root / "brain" / "patterns").mkdir(parents=True, exist_ok=True)
    (root / "evals").mkdir(parents=True, exist_ok=True)
    (root / ".noodle").mkdir(parents=True, exist_ok=True)
    (root / ".noodle" / "backlog.json").write_text(
        json.dumps({"schemaVersion": 1, "items": []}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (root / "brain" / "index.md").write_text(
        "# Brain 索引\n\n"
        "<!-- AUTO-SESSIONS:START -->\n"
        "<!-- AUTO-SESSIONS:END -->\n",
        encoding="utf-8",
    )
    (root / "pstack.config.json").write_text(
        json.dumps(
            {
                "schemaVersion": 1,
                "trustMode": "supervised",
                "rsi": {"staleDays": 30, "repeatThreshold": 2, "targetCodeEnforcedPct": 80},
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


class TestRsiEngine(unittest.TestCase):
    def test_reflect_writes_session_jsonl_and_idempotent_index(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root = Path(tmp)
            _init_minimal_root(root)

            res1 = rsi_engine.reflect(
                root=root,
                title="占座超时未打日志",
                symptom="重试失败后缺少 serialNumber 线索",
                lesson="重试分支必须打印 [occupy-retry] serialNumber=... reason=...",
                category="prose",
                pattern_key="occupy-missing-log",
                evidence="trace-001",
            )
            self.assertFalse(res1["promoted"])
            self.assertEqual(res1["pattern_key"], "occupy-missing-log")
            note_path = Path(res1["session_note"])
            if not note_path.is_absolute():
                note_path = root / note_path
            self.assertTrue(note_path.exists())
            note_text = note_path.read_text(encoding="utf-8")
            self.assertIn("type: session", note_text)
            self.assertIn("pattern_key: occupy-missing-log", note_text)

            # 再次写入同一 pattern，验证 brain/index.md 锚点块仅保留一份且记录幂等更新。
            res2 = rsi_engine.reflect(
                root=root,
                title="占座超时未打日志",
                symptom="再次漏打 serialNumber",
                lesson="把日志检查下沉为 diff 守卫",
                category="prose",
                pattern_key="occupy-missing-log",
            )
            self.assertFalse(res2["promoted"])

            index_text = (root / "brain" / "index.md").read_text(encoding="utf-8")
            self.assertEqual(index_text.count("<!-- AUTO-SESSIONS:START -->"), 1)
            self.assertEqual(index_text.count("<!-- AUTO-SESSIONS:END -->"), 1)

            rows = _read_jsonl(root / "evals" / "corrections.jsonl")
            self.assertEqual(len(rows), 2)
            self.assertTrue(all(not r["promoted"] for r in rows))

            # 直接使用代码强制类目时应立即标记为 promoted=True。
            res3 = rsi_engine.reflect(
                root=root,
                title="补齐单测防止回归",
                symptom="边界条件重复失败",
                lesson="在单测中锁定空输入返回",
                category="unit-test",
                pattern_key="empty-input-guard",
            )
            self.assertTrue(res3["promoted"])

    def test_ruminate_detects_repeats_transcripts_and_zero_commit_git(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root = Path(tmp)
            _init_minimal_root(root)

            rsi_engine.reflect(
                root=root,
                title="漏合并双引擎",
                symptom="只统计了老 iOS",
                lesson="始终合并 ios 与 intelligent_ios",
                category="prose",
                pattern_key="ios-dual-engine",
            )
            rsi_engine.reflect(
                root=root,
                title="漏合并双引擎复发",
                symptom="再次遗漏新引擎",
                lesson="用 verify 脚本强校验",
                category="brain-pattern",
                pattern_key="ios-dual-engine",
            )

            transcript = root / "session.log"
            transcript.write_text(
                "step1 ok\n"
                "[FAIL] verify_559 failed\n"
                "ERROR timeout calling upstream\n"
                "/correct 再次忘记合并双引擎\n",
                encoding="utf-8",
            )

            # 创建 0-commit git 仓库，确保 ruminate 不会崩溃。
            empty_repo = root / "empty-repo"
            empty_repo.mkdir()
            git_init = subprocess.run(
                ["git", "init", str(empty_repo)],
                capture_output=True,
                text=True,
            )
            repo_arg = empty_repo if git_init.returncode == 0 else None

            rum1 = rsi_engine.ruminate(
                root=root,
                transcript_paths=[transcript],
                repo_path=repo_arg,
                days=14,
                write_backlog=True,
            )
            repeats = rum1["unpromoted_repeats"]
            self.assertEqual(len(repeats), 1)
            self.assertEqual(repeats[0]["pattern_key"], "ios-dual-engine")
            self.assertEqual(repeats[0]["count"], 2)
            self.assertTrue(len(rum1["transcript_signals"]) >= 1)
            self.assertIsInstance(rum1["git_signals"], list)
            self.assertEqual(len(rum1["queued_backlog_ids"]), 1)

            # 二次执行必须按 dedupe_key 去重，不得重复写入 backlog。
            rum2 = rsi_engine.ruminate(
                root=root,
                transcript_paths=[transcript],
                repo_path=repo_arg,
                days=14,
                write_backlog=True,
            )
            backlog = json.loads((root / ".noodle" / "backlog.json").read_text(encoding="utf-8"))
            self.assertEqual(len(backlog["items"]), 1)
            self.assertEqual(backlog["items"][0]["dedupe_key"], "rsi-promote:ios-dual-engine")
            self.assertEqual(len(rum2["queued_backlog_ids"]), 0)

    def test_meditate_detects_orphans_stale_broken_links_and_prunes(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root = Path(tmp)
            _init_minimal_root(root)

            # 正常被索引的笔记（包含一个断链 [[missing-note]]）
            linked = root / "brain" / "patterns" / "active-pattern.md"
            linked.write_text(
                "---\ndate: 2026-12-29\ntype: pattern\nstatus: active\n---\n\n"
                "引用不存在的 [[missing-note]]\n",
                encoding="utf-8",
            )
            # 孤儿笔记（未在 brain/index.md 中引用）
            orphan = root / "brain" / "patterns" / "orphan-note.md"
            orphan.write_text(
                "---\ndate: 2026-12-29\ntype: pattern\nstatus: active\n---\n\n孤儿内容\n",
                encoding="utf-8",
            )
            # 过期草稿笔记
            old_date = (datetime.now() - timedelta(days=60)).strftime("%Y-%m-%d")
            stale_draft = root / "brain" / "patterns" / "old-draft.md"
            stale_draft.write_text(
                f"---\ndate: {old_date}\ntype: pattern\nstatus: draft\n---\n\n过期草稿\n",
                encoding="utf-8",
            )
            (root / "brain" / "index.md").write_text(
                "# Brain 索引\n\n"
                "- [[active-pattern]]\n"
                "- [[old-draft]]\n\n"
                "<!-- AUTO-SESSIONS:START -->\n"
                "<!-- AUTO-SESSIONS:END -->\n",
                encoding="utf-8",
            )

            audit = rsi_engine.meditate(root=root, stale_days=30, apply_prune=False)
            self.assertFalse(audit["passed"])
            self.assertTrue(any("orphan-note" in str(x) for x in audit["orphans"]))
            self.assertTrue(any("old-draft" in str(x) for x in audit["stale_notes"]))
            self.assertTrue(any("missing-note" in str(x) for x in audit["broken_wikilinks"]))
            self.assertTrue(stale_draft.exists())

            pruned = rsi_engine.meditate(root=root, stale_days=30, apply_prune=True)
            self.assertTrue(any("old-draft" in str(x) for x in pruned["pruned"]))
            self.assertFalse(stale_draft.exists())
            archived_files = list((root / "brain" / ".archive").rglob("old-draft.md"))
            self.assertEqual(len(archived_files), 1)

    def test_promote_updates_jsonl_backlog_and_rejects_non_code_category(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root = Path(tmp)
            _init_minimal_root(root)

            rsi_engine.reflect(
                root=root,
                title="漏检空返回值",
                symptom="未判空导致异常",
                lesson="增加脚本护栏",
                category="prose",
                pattern_key="null-check",
            )
            rsi_engine.reflect(
                root=root,
                title="漏检空返回值复发",
                symptom="再次 NPE",
                lesson="升级为 unit-test",
                category="brain-pattern",
                pattern_key="null-check",
            )
            rsi_engine.ruminate(root=root, write_backlog=True)

            with self.assertRaises(ValueError):
                rsi_engine.promote(
                    root=root,
                    pattern_key="null-check",
                    target_category="prose",
                    artifact_path="docs/note.md",
                )

            promoted = rsi_engine.promote(
                root=root,
                pattern_key="null-check",
                target_category="unit-test",
                artifact_path="tests/test_null_check.py",
            )
            self.assertEqual(promoted["updated_records"], 2)
            self.assertEqual(promoted["artifact"], "tests/test_null_check.py")

            rows = _read_jsonl(root / "evals" / "corrections.jsonl")
            self.assertTrue(all(r["promoted"] is True for r in rows))
            self.assertTrue(all(r.get("promoted_category") == "unit-test" for r in rows))

            backlog = json.loads((root / ".noodle" / "backlog.json").read_text(encoding="utf-8"))
            self.assertEqual(backlog["items"][0]["status"], "done")

            sc = rsi_engine.scorecard(root=root)
            self.assertEqual(sc["total_corrections"], 2)
            self.assertEqual(sc["code_enforced"], 2)
            self.assertEqual(sc["code_enforced_rate_pct"], 100.0)
            self.assertEqual(sc["unpromoted_repeats"], 0)
            self.assertEqual(sc["rsi_health"], "healthy")

    def test_scorecard_empty_state(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root = Path(tmp)
            _init_minimal_root(root)
            sc = rsi_engine.scorecard(root=root)
            self.assertEqual(sc["total_corrections"], 0)
            self.assertEqual(sc["code_enforced"], 0)
            self.assertEqual(sc["rsi_health"], "empty")


if __name__ == "__main__":
    unittest.main()
