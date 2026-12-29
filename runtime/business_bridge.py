"""Bridge to built-in pstack-os operational scripts, service registry, and secret vault."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

from runtime.paths import PSTACK_ROOT, ensure_legacy_on_path, get_registry

# 内置通用工具；用户可在此处按需扩展自己的内部只读脚本。
TOOLS: dict[str, Path] = {
    "freshness": PSTACK_ROOT / "scripts" / "check_repo_freshness.py",
    "diff-hygiene": PSTACK_ROOT / "scripts" / "check_diff_hygiene.py",
    "audit": PSTACK_ROOT / "runtime" / "pstack_cli.py",
}


def list_tools() -> list[dict[str, Any]]:
    """列出已桥接的脚本及其实际存在状态。"""
    return [
        {
            "name": name,
            "path": str(path),
            "exists": path.is_file(),
        }
        for name, path in TOOLS.items()
    ]


def resolve_service(query: str, root: Path = PSTACK_ROOT) -> dict[str, Any] | None:
    """按 id/name/uk/appId/purpose/aliases（忽略大小写）解析注册表中的服务。"""
    needle = query.strip().lower()
    if not needle:
        return None
    reg = get_registry(root)
    for svc in reg.get("services", []):
        candidates = [
            str(svc.get("id", "")),
            str(svc.get("name", "")),
            str(svc.get("uk", "")),
            str(svc.get("appId", "")),
            str(svc.get("purpose", "")),
            *[str(a) for a in svc.get("aliases", [])],
        ]
        if any(c.strip().lower() == needle for c in candidates if c):
            return svc
    return None


def vault_status(root: Path = PSTACK_ROOT) -> dict[str, Any]:
    """检查注册表声明的 secretKeys 配置完备度；仅返回 OK / MISSING，永不暴露值。"""
    ensure_legacy_on_path()
    from lib.secrets import check_secrets

    reg = get_registry(root)
    keys = [str(k) for k in reg.get("secretKeys", []) if k]
    raw = check_secrets(keys)
    key_states: dict[str, str] = {}
    ok_count = 0
    for key in keys:
        is_ok = bool(raw.get(key, {}).get("configured"))
        key_states[key] = "OK" if is_ok else "MISSING"
        if is_ok:
            ok_count += 1
    return {
        "total": len(keys),
        "ok": ok_count,
        "missing": len(keys) - ok_count,
        "keys": key_states,
    }


def run_tool(
    tool_name: str,
    extra_args: list[str] | None = None,
    dry_run: bool = False,
    root: Path = PSTACK_ROOT,
) -> dict[str, Any]:
    """调用已桥接的工具脚本，并通过 lib.output_guard 防止大输出撑爆上下文。"""
    del root
    if tool_name not in TOOLS:
        raise ValueError(f"Unknown bridge tool '{tool_name}'. Available: {sorted(TOOLS)}")

    script_path = TOOLS[tool_name]
    args = list(extra_args) if extra_args else []
    cmd = [sys.executable, str(script_path), *args]

    if dry_run:
        return {
            "tool": tool_name,
            "command": cmd,
            "dry_run": True,
            "returncode": 0,
            "output": "",
            "spilled_path": None,
        }

    if not script_path.is_file():
        return {
            "tool": tool_name,
            "command": cmd,
            "dry_run": False,
            "returncode": 127,
            "output": f"[bridge.run] missing script: {script_path}",
            "spilled_path": None,
        }

    ensure_legacy_on_path()
    from lib.output_guard import guard_output

    proc = subprocess.run(
        cmd,
        cwd=str(PSTACK_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    combined = proc.stdout or ""
    if proc.stderr:
        combined = f"{combined}\n--- stderr ---\n{proc.stderr}" if combined else proc.stderr

    guarded = guard_output(
        combined,
        max_bytes=20_000,
        max_lines=200,
        prefix=f"bridge_{tool_name}",
    )
    return {
        "tool": tool_name,
        "command": cmd,
        "dry_run": False,
        "returncode": proc.returncode,
        "output": guarded["text"],
        "spilled_path": guarded["spillPath"],
    }
