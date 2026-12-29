"""跨平台路径环境变量（PSTACK_OS_HOME）、switch_host 与 install_pstack_hooks 单元测试。"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from lib import secrets  # noqa: E402
from runtime import paths  # noqa: E402
from scripts import install_pstack_hooks, switch_host  # noqa: E402


def _make_mini_repo(root: Path) -> None:
    """构建最小模拟仓库，用于验证跨平台宿主同步与 Hook 安装。"""
    (root / "skills" / "demo").mkdir(parents=True, exist_ok=True)
    (root / "hooks").mkdir(parents=True, exist_ok=True)
    (root / "skills" / "demo" / "SKILL.md").write_text(
        "---\nname: demo\ndescription: Demo.\n---\n# demo\n",
        encoding="utf-8",
    )
    (root / "hooks" / "pre_commit_guard.py").write_text("print('ok')\n", encoding="utf-8")
    (root / "hooks" / "agy_hook_adapter.py").write_text("print('{}')\n", encoding="utf-8")
    (root / "AGENTS.md").write_text("# Agents\n", encoding="utf-8")
    (root / "CLAUDE.md").write_text("# Agents\n", encoding="utf-8")
    (root / "pstack.config.json").write_text(json.dumps({"schemaVersion": 1}), encoding="utf-8")


class TestCrossPlatformOps(unittest.TestCase):
    def test_get_pstack_home_and_python_cmd(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            fake = Path(tmp) / "custom-pstack"
            _make_mini_repo(fake)
            with mock.patch.dict(os.environ, {"PSTACK_OS_HOME": str(fake)}, clear=False):
                self.assertEqual(paths.get_pstack_home(), fake.resolve())
                cands = secrets.get_secrets_file_candidates()
                self.assertIn(fake.resolve() / ".secrets" / "secrets.local.json", cands)

            invalid = Path(tmp) / "missing-dir"
            with mock.patch.dict(os.environ, {"PSTACK_OS_HOME": str(invalid)}, clear=False):
                self.assertEqual(paths.get_pstack_home(REPO_ROOT), REPO_ROOT.resolve())

        self.assertEqual(paths.detect_python_command("windows"), "python")
        self.assertEqual(paths.detect_python_command("posix"), "python3")

    def test_switch_host_windows_and_posix_rendering(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            repo = Path(tmp) / "my-pstack"
            win_home = Path(tmp) / "home-win"
            posix_home = Path(tmp) / "home-posix"
            _make_mini_repo(repo)

            # Dry-run 不得落盘任何文件
            switch_host.sync_hosts(
                targets=["antigravity-global"],
                mode="copy",
                install_agy_hooks=True,
                repo_root=repo,
                home_dir=win_home,
                platform_override="windows",
                dry_run=True,
            )
            self.assertFalse((win_home / ".gemini" / "config" / "hooks.json").exists())

            # Windows 模式渲染 python
            switch_host.sync_hosts(
                targets=["antigravity-global", "claude"],
                mode="copy",
                install_agy_hooks=True,
                repo_root=repo,
                home_dir=win_home,
                platform_override="windows",
            )
            win_hooks = json.loads((win_home / ".gemini" / "config" / "hooks.json").read_text(encoding="utf-8"))
            win_cmd = win_hooks["pstack-session-brief"]["SessionStart"][0]["command"]
            self.assertTrue(win_cmd.startswith("python "))
            self.assertNotIn("AI_Profile", win_cmd)
            self.assertTrue((win_home / ".claude" / "skills" / "demo" / "SKILL.md").is_file())

            # POSIX (macOS/Linux) 模式渲染 python3
            switch_host.sync_hosts(
                targets=["antigravity-global", "codex"],
                mode="copy",
                install_agy_hooks=True,
                repo_root=repo,
                home_dir=posix_home,
                platform_override="posix",
            )
            posix_hooks = json.loads((posix_home / ".gemini" / "config" / "hooks.json").read_text(encoding="utf-8"))
            posix_cmd = posix_hooks["pstack-session-brief"]["SessionStart"][0]["command"]
            self.assertTrue(posix_cmd.startswith("python3 "))
            self.assertIn("agy_hook_adapter.py", posix_cmd)
            self.assertTrue((posix_home / ".codex" / "AGENTS.md").is_file())

    def test_install_pstack_hooks_portable_and_idempotent(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            pstack_dir = Path(tmp) / "pstack-home"
            biz_repo = Path(tmp) / "biz-repo"
            _make_mini_repo(pstack_dir)
            biz_repo.mkdir(parents=True, exist_ok=True)
            subprocess.run(["git", "init"], cwd=biz_repo, check=True, capture_output=True)

            # Dry-run 不创建 hook 文件
            r_dry = install_pstack_hooks.install_hook(
                repo_path=biz_repo,
                do_install=True,
                pstack_root=pstack_dir,
                dry_run=True,
            )
            self.assertEqual(r_dry["status"], "dry-run")
            hook_file = biz_repo / ".git" / "hooks" / "pre-commit"
            self.assertFalse(hook_file.exists())

            # 先写入既有 hook，验证追加模式保留原内容且使用 LF 与 PSTACK_OS_HOME
            hook_file.parent.mkdir(parents=True, exist_ok=True)
            hook_file.write_text("#!/bin/sh\necho existing-hook\n", encoding="utf-8", newline="\n")
            r_app = install_pstack_hooks.install_hook(
                repo_path=biz_repo,
                do_install=True,
                pstack_root=pstack_dir,
            )
            self.assertEqual(r_app["status"], "appended")
            raw_bytes = hook_file.read_bytes()
            self.assertNotIn(b"\r\n", raw_bytes)
            content = raw_bytes.decode("utf-8")
            self.assertIn("echo existing-hook", content)
            self.assertIn("PSTACK_OS_HOME", content)
            self.assertIn("command -v python3", content)

            # 第二次执行应幂等跳过
            r_dup = install_pstack_hooks.install_hook(
                repo_path=biz_repo,
                do_install=True,
                pstack_root=pstack_dir,
            )
            self.assertEqual(r_dup["status"], "already-installed")

    def test_windows_cmd_calls_avoid_text_decoding(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            src = Path(tmp) / "src-skills"
            dst = Path(tmp) / "dst-skills"
            src.mkdir(parents=True, exist_ok=True)
            dst.mkdir(parents=True, exist_ok=True)
            fake_proc = subprocess.CompletedProcess(args=[], returncode=0, stdout=b"", stderr=b"")

            with mock.patch.object(switch_host.subprocess, "run", return_value=fake_proc) as mock_run:
                switch_host._link_or_copy_dir(src, dst, mode="symlink", is_win=True)
                switch_host._remove_link_or_tree(dst, is_win=True)

            self.assertEqual(mock_run.call_count, 2)
            for call in mock_run.call_args_list:
                kwargs = call.kwargs
                self.assertTrue(kwargs.get("capture_output"))
                self.assertFalse(kwargs.get("text"))
                self.assertIsNone(kwargs.get("encoding"))

    def test_shell_wrappers_use_lf_only(self) -> None:
        for name in ("switch-host.sh", "install-pstack-hooks.sh"):
            sh_path = REPO_ROOT / "scripts" / name
            self.assertTrue(sh_path.is_file(), msg=f"missing {name}")
            raw = sh_path.read_bytes()
            self.assertNotIn(b"\r\n", raw, msg=f"{name} must use LF line endings for macOS/Linux")
            self.assertTrue(raw.startswith(b"#!/usr/bin/env sh\n"))


if __name__ == "__main__":
    unittest.main()
