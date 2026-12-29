#!/usr/bin/env python3
"""跨平台 Git pre-commit 守卫安装器（Windows / macOS / Linux，纯 Python 标准库）。"""

from __future__ import annotations

import argparse
import os
import stat
import sys
from pathlib import Path
from typing import Any

MARKER = "hooks/pre_commit_guard.py"


def build_hook_snippet(pstack_root: Path) -> str:
    """生成 POSIX 可移植 pre-commit 片段：优先读 PSTACK_OS_HOME，自动适配 python3/python。"""
    resolved = str(pstack_root.resolve()).replace("\\", "/")
    return (
        "# pstack-os pre-commit guard\n"
        f'PSTACK_HOME="${{PSTACK_OS_HOME:-{resolved}}}"\n'
        "if command -v python3 >/dev/null 2>&1; then\n"
        '  PSTACK_PY="python3"\n'
        "else\n"
        '  PSTACK_PY="python"\n'
        "fi\n"
        '"$PSTACK_PY" "$PSTACK_HOME/hooks/pre_commit_guard.py" --repo .\n'
        "GUARD_EXIT=$?\n"
        "if [ $GUARD_EXIT -ne 0 ]; then\n"
        "  exit $GUARD_EXIT\n"
        "fi\n"
    )


def install_hook(
    *,
    repo_path: Path,
    do_install: bool = False,
    pstack_root: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """向目标 Git 仓库安全追加 pstack-os pre-commit 守卫（幂等、保留原有钩子、LF 换行）。"""
    resolved_repo = Path(repo_path).resolve()
    git_dir = resolved_repo / ".git"
    if not git_dir.exists():
        raise FileNotFoundError(f"Target path is not a Git repository: {resolved_repo}")

    root = (pstack_root or Path(__file__).resolve().parents[1]).resolve()
    guard_script = root / "hooks" / "pre_commit_guard.py"
    if not guard_script.is_file():
        raise FileNotFoundError(f"Guard script not found: {guard_script}")

    if not do_install:
        print(f"[install-pstack-hooks] check-only repo={resolved_repo} guard={guard_script}")
        return {"status": "checked", "repo": str(resolved_repo), "guard": str(guard_script)}

    hooks_dir = git_dir / "hooks"
    hook_file = hooks_dir / "pre-commit"
    snippet = build_hook_snippet(root)

    if dry_run:
        print(f"[DRY-RUN] target hook: {hook_file}")
        print("[DRY-RUN] append snippet:")
        print(snippet.rstrip("\n"))
        print("[install-pstack-hooks] DONE")
        return {"status": "dry-run", "hook_file": str(hook_file), "snippet": snippet}

    hooks_dir.mkdir(parents=True, exist_ok=True)
    if hook_file.is_file():
        existing = hook_file.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
        if MARKER in existing:
            print(f"[OK] pre-commit 已包含 pstack-os 守卫，跳过重复写入: {hook_file}")
            return {"status": "already-installed", "hook_file": str(hook_file)}
        updated = existing.rstrip() + "\n\n" + snippet
        hook_file.write_text(updated, encoding="utf-8", newline="\n")
        action = "appended"
    else:
        full_hook = "#!/bin/sh\n\n" + snippet
        hook_file.write_text(full_hook, encoding="utf-8", newline="\n")
        action = "created"

    # macOS/Linux 上 Git pre-commit 必须具备可执行权限。
    if os.name != "nt":
        current_mode = hook_file.stat().st_mode
        hook_file.chmod(current_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    print(f"[OK] pre-commit {action}: {hook_file}")
    print("[install-pstack-hooks] DONE")
    return {"status": action, "hook_file": str(hook_file)}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except Exception:
            pass

    parser = argparse.ArgumentParser(description="Cross-platform Git pre-commit hook installer for pstack-os")
    parser.add_argument("--repo-path", required=True, help="Target Git repository path")
    parser.add_argument("--install-hook", action="store_true", help="Actually install/append the pre-commit hook")
    parser.add_argument("--pstack-root", default="", help="Optional override for pstack-os root")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    install_hook(
        repo_path=Path(args.repo_path),
        do_install=args.install_hook,
        pstack_root=Path(args.pstack_root) if args.pstack_root else None,
        dry_run=args.dry_run,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
