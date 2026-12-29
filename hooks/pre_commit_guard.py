#!/usr/bin/env python3
"""Pre-commit guard hook: blocks secret leaks, obsolete paths, and diff hygiene errors."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

_PSTACK_ROOT = Path(__file__).resolve().parents[1]
if str(_PSTACK_ROOT) not in sys.path:
    sys.path.insert(0, str(_PSTACK_ROOT))

from runtime import gatekeeper
from runtime.paths import LEGACY_ROOT, PSTACK_ROOT


def _collect_staged_added_lines(repo: Path) -> list[tuple[str, str]]:
    """提取 git 暂存区新增行，用于精准拦截本次提交新引入的凭据泄漏或过期路径。"""
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "diff", "--cached", "-U0", "--no-color"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
    except (FileNotFoundError, OSError, subprocess.TimeoutExpired):
        return []
    if proc.returncode != 0:
        return []

    lines: list[tuple[str, str]] = []
    current_file = "<unknown>"
    for raw in proc.stdout.splitlines():
        if raw.startswith("+++ b/"):
            current_file = raw[6:].strip()
        elif raw.startswith("+") and not raw.startswith("+++"):
            lines.append((current_file, raw[1:]))
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="pstack-os pre-commit guard")
    parser.add_argument("--repo", default=str(PSTACK_ROOT))
    args = parser.parse_args(argv)

    repo = Path(args.repo).resolve()
    errors: list[str] = []

    added_lines = _collect_staged_added_lines(repo)
    if added_lines:
        hits = gatekeeper.check_text_lines_for_guards(added_lines)
        errors.extend(f"guard: {h}" for h in hits)

    diff_hygiene = LEGACY_ROOT / "scripts" / "check_diff_hygiene.py"
    if diff_hygiene.is_file() and (repo / ".git").exists():
        proc = subprocess.run(
            [sys.executable, str(diff_hygiene), "--repo", str(repo)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        if proc.returncode != 0:
            detail = (proc.stdout or proc.stderr).strip()
            if detail:
                print(detail, file=sys.stderr)
            errors.append(f"check_diff_hygiene failed (rc={proc.returncode})")

    if errors:
        print(f"[hook.pre-commit] status=FAIL errors={len(errors)}", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print("[hook.pre-commit] status=PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
