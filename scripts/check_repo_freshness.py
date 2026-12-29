#!/usr/bin/env python3
"""Read-only Git freshness inspector to prevent mistaking stale local code for production state."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from lib.registry import list_services

DEFAULT_STALE_DAYS = 7


def _run_git(repo: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def inspect_repo(path: Path, *, stale_days: int = DEFAULT_STALE_DAYS) -> dict[str, Any]:
    """Inspect a single local repository without modifying any Git state."""
    info: dict[str, Any] = {
        "path": str(path),
        "exists": path.exists(),
        "isGitRepo": False,
        "branch": None,
        "head": None,
        "commitDate": None,
        "ageDays": None,
        "dirtyFilesCount": 0,
        "stale": False,
        "warnings": [],
    }
    if not path.exists():
        info["warnings"].append("NOT_FOUND: 目录不存在")
        return info

    inside = _run_git(path, ["rev-parse", "--is-inside-work-tree"])
    if inside.returncode != 0 or inside.stdout.strip() != "true":
        info["warnings"].append("NOT_GIT_REPO: 非 Git 仓库")
        return info
    info["isGitRepo"] = True

    branch_proc = _run_git(path, ["rev-parse", "--abbrev-ref", "HEAD"])
    if branch_proc.returncode == 0:
        info["branch"] = branch_proc.stdout.strip()

    head_proc = _run_git(path, ["log", "-1", "--format=%H|%cI"])
    if head_proc.returncode == 0 and "|" in head_proc.stdout:
        commit_hash, commit_iso = head_proc.stdout.strip().split("|", 1)
        info["head"] = commit_hash[:12]
        info["commitDate"] = commit_iso
        try:
            dt = datetime.fromisoformat(commit_iso.replace("Z", "+00:00"))
            age = max((datetime.now(timezone.utc) - dt.astimezone(timezone.utc)).total_seconds() / 86400.0, 0.0)
            info["ageDays"] = round(age, 1)
            if age > stale_days:
                info["stale"] = True
                info["warnings"].append(
                    f"STALE_LOCAL_REPO: 本地最新提交距今 {info['ageDays']} 天（>{stale_days}天），排障前请先核对线上部署 commit"
                )
        except ValueError:
            pass
    else:
        info["warnings"].append("NO_COMMITS: 仓库尚无提交记录")

    status_proc = _run_git(path, ["status", "--short"])
    if status_proc.returncode == 0:
        dirty_lines = [ln for ln in status_proc.stdout.splitlines() if ln.strip()]
        info["dirtyFilesCount"] = len(dirty_lines)
        if dirty_lines:
            info["warnings"].append(f"DIRTY_WORKTREE: 存在 {len(dirty_lines)} 项未提交变动，勿混同线上代码")

    # 显式提醒证据边界：本地源码不等价于线上运行版本
    info["warnings"].append("EVIDENCE_NOTE: 本地代码≠线上版本，定性线上事故前请核对发布版本/分支")
    return info


def collect_target_repos(args: argparse.Namespace) -> list[Path]:
    targets: list[Path] = [Path(p) for p in args.repo]
    if args.all_registered:
        seen: set[str] = {str(p).lower() for p in targets}
        for svc in list_services():
            local_repo = str(svc.get("localRepo", "")).strip()
            if local_repo and local_repo.lower() not in seen:
                seen.add(local_repo.lower())
                targets.append(Path(local_repo))
    if not targets:
        targets.append(Path("."))
    return targets


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", action="append", default=[], help="Local repository path (repeatable)")
    parser.add_argument("--all-registered", action="store_true", help="Inspect all unique localRepo entries in registry")
    parser.add_argument("--stale-days", type=int, default=DEFAULT_STALE_DAYS, help="Warn if latest commit is older than N days")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    results = [inspect_repo(p, stale_days=args.stale_days) for p in collect_target_repos(args)]

    if args.json:
        print(json.dumps({"repos": results}, ensure_ascii=False, indent=2))
        return 0

    for item in results:
        status = "STALE" if item["stale"] else ("OK" if item["isGitRepo"] else "SKIP")
        print(
            f"[{status}] {item['path']} | branch={item['branch']} | head={item['head']} | "
            f"ageDays={item['ageDays']} | dirty={item['dirtyFilesCount']}"
        )
        for w in item["warnings"]:
            print(f"    - {w}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
