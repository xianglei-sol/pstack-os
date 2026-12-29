#!/usr/bin/env python3
"""Session-start hook: prints a compact pstack-os briefing."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_PSTACK_ROOT = Path(__file__).resolve().parents[1]
if str(_PSTACK_ROOT) not in sys.path:
    sys.path.insert(0, str(_PSTACK_ROOT))

from runtime import noodle_engine, rsi_engine
from runtime.paths import PSTACK_ROOT, load_config


def main(argv: list[str] | None = None) -> int:
    # Windows 控制台默认编码可能非 UTF-8，强制切换防止中文简报乱码或报错。
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:
        pass

    parser = argparse.ArgumentParser(description="pstack-os session start brief")
    parser.add_argument("--root", default=str(PSTACK_ROOT))
    args = parser.parse_args(argv)

    root = Path(args.root)
    cfg = load_config(root)
    orders = noodle_engine.load_orders(root).get("orders", [])
    active_orders = [o for o in orders if o.get("status") in noodle_engine.ACTIVE_ORDER_STATUSES]
    card = rsi_engine.scorecard(root)

    print(
        f"[pstack-session] trustMode={cfg.get('trustMode', 'supervised')} | "
        f"activeOrders={len(active_orders)} | "
        f"rsiHealth={card['rsi_health']} | "
        f"codeEnforced={card['code_enforced_rate_pct']}% ({card['code_enforced']}/{card['total_corrections']})"
    )
    if card["unpromoted_repeats"] > 0:
        print(
            f"[ALERT] 检测到 {card['unpromoted_repeats']} 个未晋升的重复纠错模式，"
            "建议执行 `pstack_cli rsi ruminate --write-backlog` 推进结构化固化。"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
