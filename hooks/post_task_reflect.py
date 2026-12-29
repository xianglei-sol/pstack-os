#!/usr/bin/env python3
"""Post-task hook: records an RSI reflection or emits a reminder on failure."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_PSTACK_ROOT = Path(__file__).resolve().parents[1]
if str(_PSTACK_ROOT) not in sys.path:
    sys.path.insert(0, str(_PSTACK_ROOT))

from runtime import rsi_engine
from runtime.paths import PSTACK_ROOT


def main(argv: list[str] | None = None) -> int:
    # Windows 控制台默认编码可能非 UTF-8，强制切换防止中文提醒乱码或报错。
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:
        pass

    parser = argparse.ArgumentParser(description="pstack-os post-task reflection hook")
    parser.add_argument("--root", default=str(PSTACK_ROOT))
    parser.add_argument("--failed", action="store_true", help="Mark task as failed to prompt reflection")
    parser.add_argument("--title", default="")
    parser.add_argument("--symptom", default="")
    parser.add_argument("--lesson", default="")
    parser.add_argument("--category", default="brain-pattern", choices=sorted(rsi_engine.VALID_CATEGORIES))
    parser.add_argument("--pattern-key", default="")
    parser.add_argument("--evidence", default="")
    parser.add_argument("--verified-commit", default="")
    args = parser.parse_args(argv)

    if args.title:
        res = rsi_engine.reflect(
            Path(args.root),
            title=args.title,
            symptom=args.symptom or "任务执行后反思记录",
            lesson=args.lesson or "待补充具体防错措施",
            category=args.category,
            pattern_key=args.pattern_key,
            evidence=args.evidence,
            verified_commit=args.verified_commit,
        )
        print(json.dumps(res, ensure_ascii=False))
        return 0

    if args.failed:
        print(
            "[hook.post-task] 检测到任务失败，请执行 "
            "`pstack_cli rsi reflect --title <...> --symptom <...> --lesson <...> --category <...>` 沉淀教训。"
        )
    else:
        print("[hook.post-task] status=OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
