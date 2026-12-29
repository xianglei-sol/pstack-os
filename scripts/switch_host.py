#!/usr/bin/env python3
"""跨平台宿主同步核心（Windows / macOS / Linux，纯 Python 标准库）。"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ALLOWED_TARGETS = ("antigravity-workspace", "antigravity-global", "codex", "claude", "cursor")
ALLOWED_MODES = ("symlink", "copy")


def _log(node: str, **fields: Any) -> None:
    kv = " ".join(f"{k}={v}" for k, v in fields.items())
    print(f"[{node}] {kv}")


def _is_windows(platform_override: str | None = None) -> bool:
    if platform_override:
        return platform_override.strip().lower() in {"windows", "win32", "nt"}
    return os.name == "nt"


def _python_cmd(platform_override: str | None = None) -> str:
    return "python" if _is_windows(platform_override) else "python3"


def _posix_path(path: Path) -> str:
    return str(path.resolve()).replace("\\", "/")


def render_agy_hooks_json(adapter_command_path: str, py_cmd: str) -> str:
    """按宿主平台渲染 Antigravity hooks.json，确保全局或工作区都能找到适配器脚本。"""
    payload = {
        "pstack-session-brief": {
            "SessionStart": [
                {
                    "type": "command",
                    "command": f"{py_cmd} {adapter_command_path} --event session-start",
                    "timeout": 15,
                }
            ]
        },
        "pstack-safety-gate": {
            "PreToolUse": [
                {
                    "matcher": "run_command",
                    "hooks": [
                        {
                            "type": "command",
                            "command": f"{py_cmd} {adapter_command_path} --event pre-tool-use",
                            "timeout": 10,
                        }
                    ],
                }
            ]
        },
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def _ensure_dir(path: Path, dry_run: bool) -> None:
    if path.exists():
        return
    if dry_run:
        _log("DRY-RUN", action="mkdir", path=path)
        return
    path.mkdir(parents=True, exist_ok=True)
    _log("OK", action="mkdir", path=path)


def _write_text_utf8_lf(path: Path, content: str, dry_run: bool) -> None:
    if dry_run:
        _log("DRY-RUN", action="write", path=path)
        return
    _ensure_dir(path.parent, dry_run=False)
    # 若目标是软链接，先删链接自身再写，避免误改仓库源文件。
    if path.is_symlink():
        path.unlink()
    path.write_text(content, encoding="utf-8", newline="\n")
    _log("OK", action="write", path=path)


def _sync_file(src: Path, dst: Path, mode: str, dry_run: bool, is_win: bool) -> None:
    if dry_run:
        _log("DRY-RUN", action="sync-file", src=src, dst=dst, mode=mode)
        return
    _ensure_dir(dst.parent, dry_run=False)
    if dst.is_symlink() or dst.is_file():
        dst.unlink()
    if mode == "symlink":
        try:
            os.symlink(src, dst)
            _log("OK", action="symlink", dst=dst, target=src)
            return
        except OSError as exc:
            # Windows 非管理员或无开发者模式时无法创建文件软链，自动降级为复制。
            _log("WARN", action="symlink-fallback-copy", dst=dst, reason=exc.__class__.__name__)
    shutil.copy2(src, dst)
    _log("OK", action="copy", dst=dst, src=src, platform="windows" if is_win else "posix")


def _run_cmd_bytes(args: list[str]) -> subprocess.CompletedProcess[bytes]:
    # 中文 Windows 的 cmd.exe 输出为 GBK；Python 3.15 默认 UTF-8 模式下用 text=True 会触发解码异常，
    # 此处仅依赖 returncode，按字节捕获以彻底规避跨编码解码崩溃。
    return subprocess.run(args, capture_output=True)


def _remove_link_or_tree(path: Path, is_win: bool) -> None:
    if path.is_symlink():
        path.unlink()
        return
    if is_win:
        # Windows Junction 在 Python 中可能不表现为 is_symlink，优先用 rmdir 仅拆联接点。
        res = _run_cmd_bytes(["cmd", "/c", "rmdir", str(path)])
        if res.returncode == 0:
            return
    if path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def _link_or_copy_dir(src: Path, dst: Path, mode: str, is_win: bool) -> None:
    if mode == "symlink":
        if is_win:
            res = _run_cmd_bytes(["cmd", "/c", "mklink", "/J", str(dst), str(src)])
            if res.returncode == 0:
                _log("OK", action="junction", dst=dst, target=src)
                return
            _log("WARN", action="junction-fallback-copy", dst=dst)
        else:
            try:
                os.symlink(src, dst, target_is_directory=True)
                _log("OK", action="symlink", dst=dst, target=src)
                return
            except OSError as exc:
                _log("WARN", action="symlink-fallback-copy", dst=dst, reason=exc.__class__.__name__)
    shutil.copytree(src, dst)
    _log("OK", action="copy-dir", dst=dst, src=src)


def _sync_skills_tree(src_dir: Path, dst_dir: Path, mode: str, dry_run: bool, is_win: bool) -> None:
    if dry_run:
        _log("DRY-RUN", action="sync-skills", src=src_dir, dst=dst_dir, mode=mode)
        return
    _ensure_dir(dst_dir.parent, dry_run=False)
    if dst_dir.exists() or dst_dir.is_symlink():
        if dst_dir.is_symlink():
            dst_dir.unlink()
        elif is_win:
            # 仅拆联接点；若是实体目录则按子技能增量同步，避免误删用户自建技能。
            res = _run_cmd_bytes(["cmd", "/c", "rmdir", str(dst_dir)])
            if res.returncode != 0:
                _log("WARN", action="merge-existing-skills-dir", dst=dst_dir)
                for skill in sorted(p for p in src_dir.iterdir() if p.is_dir()):
                    child_dst = dst_dir / skill.name
                    if child_dst.exists() or child_dst.is_symlink():
                        _remove_link_or_tree(child_dst, is_win)
                    _link_or_copy_dir(skill, child_dst, mode, is_win)
                return
        else:
            _log("WARN", action="merge-existing-skills-dir", dst=dst_dir)
            for skill in sorted(p for p in src_dir.iterdir() if p.is_dir()):
                child_dst = dst_dir / skill.name
                if child_dst.exists() or child_dst.is_symlink():
                    _remove_link_or_tree(child_dst, is_win)
                _link_or_copy_dir(skill, child_dst, mode, is_win)
            return
    _link_or_copy_dir(src_dir, dst_dir, mode, is_win)


def sync_hosts(
    *,
    targets: list[str],
    mode: str = "symlink",
    install_agy_hooks: bool = False,
    repo_root: Path | None = None,
    home_dir: Path | None = None,
    platform_override: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """将仓库的 skills、宪章与可选 Antigravity hooks 同步到目标宿主目录。"""
    if mode not in ALLOWED_MODES:
        raise ValueError(f"Invalid mode '{mode}'. Allowed: {ALLOWED_MODES}")
    cleaned_targets: list[str] = []
    for t in targets:
        name = t.strip()
        if not name:
            continue
        if name not in ALLOWED_TARGETS:
            raise ValueError(f"Invalid target '{name}'. Allowed: {ALLOWED_TARGETS}")
        if name not in cleaned_targets:
            cleaned_targets.append(name)
    if not cleaned_targets:
        raise ValueError("At least one target is required")

    root = (repo_root or Path(__file__).resolve().parents[1]).resolve()
    home = (home_dir or Path.home()).resolve()
    is_win = _is_windows(platform_override)
    py_cmd = _python_cmd(platform_override)

    skills_src = root / "skills"
    agents_src = root / "AGENTS.md"
    claude_src = root / "CLAUDE.md" if (root / "CLAUDE.md").is_file() else agents_src

    if not skills_src.is_dir():
        raise FileNotFoundError(f"Source skills dir not found: {skills_src}")
    if not agents_src.is_file():
        raise FileNotFoundError(f"Source AGENTS.md not found: {agents_src}")

    _log("switch-host", mode=mode, dryRun=dry_run, platform="windows" if is_win else "posix", source=root)

    actions: list[str] = []
    for target in cleaned_targets:
        print(f"=== Target: {target} ===")
        if target == "antigravity-workspace":
            manifest_path = root / ".agents" / "skills.json"
            payload = json.dumps({"entries": [{"path": "skills"}]}, ensure_ascii=False, indent=2) + "\n"
            _write_text_utf8_lf(manifest_path, payload, dry_run)
            actions.append(f"workspace-manifest:{manifest_path}")
            if install_agy_hooks:
                hooks_dst = root / ".agents" / "hooks.json"
                hooks_content = render_agy_hooks_json("../hooks/agy_hook_adapter.py", py_cmd)
                _write_text_utf8_lf(hooks_dst, hooks_content, dry_run)
                actions.append(f"workspace-hooks:{hooks_dst}")
        elif target == "antigravity-global":
            base = home / ".gemini" / "config"
            manifest_path = base / "skills.json"
            skills_norm = _posix_path(skills_src)
            payload = json.dumps({"entries": [{"path": skills_norm}]}, ensure_ascii=False, indent=2) + "\n"
            _write_text_utf8_lf(manifest_path, payload, dry_run)
            _sync_file(agents_src, base / "AGENTS.md", mode, dry_run, is_win)
            actions.append(f"agy-global:{base}")
            if install_agy_hooks:
                adapter_abs = _posix_path(root / "hooks" / "agy_hook_adapter.py")
                hooks_content = render_agy_hooks_json(adapter_abs, py_cmd)
                _write_text_utf8_lf(base / "hooks.json", hooks_content, dry_run)
                actions.append(f"agy-global-hooks:{base / 'hooks.json'}")
        elif target == "codex":
            base = home / ".codex"
            _sync_file(agents_src, base / "AGENTS.md", mode, dry_run, is_win)
            _sync_skills_tree(skills_src, base / "skills", mode, dry_run, is_win)
            actions.append(f"codex:{base}")
        elif target == "claude":
            base = home / ".claude"
            _sync_file(claude_src, base / "CLAUDE.md", mode, dry_run, is_win)
            _sync_skills_tree(skills_src, base / "skills", mode, dry_run, is_win)
            actions.append(f"claude:{base}")
        elif target == "cursor":
            base = home / ".cursor"
            _sync_skills_tree(skills_src, base / "skills", mode, dry_run, is_win)
            actions.append(f"cursor:{base}")

    if is_win:
        env_hint = f'[Environment]::SetEnvironmentVariable("PSTACK_OS_HOME", "{root}", "User")'
    else:
        env_hint = f'export PSTACK_OS_HOME="{_posix_path(root)}"'
    print(f"[switch-host] 建议设置环境变量（跨目录通用）: {env_hint}")
    print("[switch-host] DONE")
    return {
        "targets": cleaned_targets,
        "mode": mode,
        "dry_run": dry_run,
        "platform": "windows" if is_win else "posix",
        "actions": actions,
        "env_hint": env_hint,
    }


def main(argv: list[str] | None = None) -> int:
    # Windows 控制台默认编码可能非 UTF-8，强制切换避免中文提示乱码。
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except Exception:
            pass

    parser = argparse.ArgumentParser(description="Cross-platform host sync for pstack-os")
    parser.add_argument("--targets", default="antigravity-global", help="Comma-separated host targets")
    parser.add_argument("--mode", default="symlink", choices=ALLOWED_MODES)
    parser.add_argument("--install-agy-hooks", action="store_true")
    parser.add_argument("--repo-root", default="")
    parser.add_argument("--home-dir", default="")
    parser.add_argument("--platform", default="", choices=["", "windows", "posix"])
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    targets = [p.strip() for p in args.targets.split(",") if p.strip()]
    sync_hosts(
        targets=targets,
        mode=args.mode,
        install_agy_hooks=args.install_agy_hooks,
        repo_root=Path(args.repo_root) if args.repo_root else None,
        home_dir=Path(args.home_dir) if args.home_dir else None,
        platform_override=args.platform or None,
        dry_run=args.dry_run,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
