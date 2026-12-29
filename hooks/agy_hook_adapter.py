#!/usr/bin/env python3
"""Antigravity 原生生命周期 Hook 适配器（符合 hooks.json protojson 契约）。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

_PSTACK_ROOT = Path(__file__).resolve().parents[1]
if str(_PSTACK_ROOT) not in sys.path:
    sys.path.insert(0, str(_PSTACK_ROOT))

from runtime import noodle_engine, rsi_engine
from runtime.paths import PSTACK_ROOT, load_config

# 拦截高危破坏性 Git 命令，避免 Agent 在未获人工确认时改写远端历史或丢弃本地改动。
DESTRUCTIVE_GIT_PATTERNS = (
    re.compile(r"\bgit\s+push\b[^\n]*(--force\b|-f\b)", re.IGNORECASE),
    re.compile(r"\bgit\s+reset\s+--hard\b", re.IGNORECASE),
)


def _read_stdin_payload() -> dict[str, Any]:
    """容错读取 stdin JSON，避免空输入或格式异常导致宿主 Hook 崩溃。"""
    try:
        raw = sys.stdin.read()
    except Exception:
        return {}
    if not raw or not raw.strip():
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def handle_session_start(root: Path) -> dict[str, Any]:
    cfg = load_config(root)
    orders = noodle_engine.load_orders(root).get("orders", [])
    active_orders = [o for o in orders if o.get("status") in noodle_engine.ACTIVE_ORDER_STATUSES]
    card = rsi_engine.scorecard(root)

    msg = (
        f"[pstack-session] trustMode={cfg.get('trustMode', 'supervised')} | "
        f"activeOrders={len(active_orders)} | "
        f"rsiHealth={card['rsi_health']} | "
        f"codeEnforced={card['code_enforced_rate_pct']}% ({card['code_enforced']}/{card['total_corrections']})"
    )
    if card["unpromoted_repeats"] > 0:
        msg += (
            f"\n[ALERT] 检测到 {card['unpromoted_repeats']} 个未晋升重复纠错模式，"
            "可运行 `python \"$PSTACK_OS_HOME/runtime/pstack_cli.py\" rsi ruminate --write-backlog` 推进固化。"
        )
    return {"injectSteps": [{"systemMessage": {"systemMessage": msg}}]}


def handle_pre_tool_use(payload: dict[str, Any]) -> dict[str, Any]:
    tool_call = payload.get("toolCall")
    if not isinstance(tool_call, dict):
        return {"decision": "allow"}

    if tool_call.get("name") == "run_command":
        args = tool_call.get("args")
        cmd = str(args.get("CommandLine", "")) if isinstance(args, dict) else ""
        for pat in DESTRUCTIVE_GIT_PATTERNS:
            if pat.search(cmd):
                return {
                    "decision": "deny",
                    "reason": "[pstack-os] 拦截高危破坏性 Git 命令（reset --hard / push --force），请先人工确认。",
                }
    return {"decision": "allow"}


def handle_post_tool_use() -> dict[str, Any]:
    return {}


def main(argv: list[str] | None = None) -> int:
    # Windows 默认控制台编码可能非 UTF-8，强制切换确保 protojson 中文输出稳定。
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except Exception:
            pass

    parser = argparse.ArgumentParser(description="Antigravity native lifecycle hook adapter for pstack-os")
    parser.add_argument("--event", required=True, choices=["session-start", "pre-tool-use", "post-tool-use"])
    parser.add_argument("--root", default=str(PSTACK_ROOT))
    args = parser.parse_args(argv)

    payload = _read_stdin_payload()
    if args.event == "session-start":
        result = handle_session_start(Path(args.root))
    elif args.event == "pre-tool-use":
        result = handle_pre_tool_use(payload)
    else:
        result = handle_post_tool_use()

    # Antigravity 要求 Hook 以 exit 0 输出合法 JSON，才能按 decision=deny 生效拦截。
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
